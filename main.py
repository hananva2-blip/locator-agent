"""Command line: find locators for a URL, or repair saved ones."""

import argparse
import json
from pathlib import Path

from demo import run_demo
from finder import PageLocators, find_locators
from page_object import build_page_object, class_name
from repair import fix_files, repair


def find(args):
    args.out.mkdir(parents=True, exist_ok=True)
    images = args.out / "images" if args.images else None
    found = find_locators(args.url, args.pages, images, args.limit)
    for number, page in enumerate(found, start=1):
        name = f"{number}_{class_name(page)}"
        (args.out / f"{name}.json").write_text(page.model_dump_json(indent=2), encoding="utf-8")
        (args.out / f"{name}.py").write_text(build_page_object(page), encoding="utf-8")
        stable = sum(element.stable for element in page.elements)
        print(f"{page.url}: {len(page.elements)} locators, {stable} stable -> {args.out / name}.py")


def fix(args):
    client = None
    if args.ai:
        import anthropic

        client = anthropic.Anthropic()
    if args.file:
        saved = PageLocators.model_validate_json(args.file.read_text(encoding="utf-8"))
        results = repair(saved, client)
    else:
        results = run_demo()
    for result in results:
        if result.status == "repaired":
            print(f"repaired ({result.found_by}): {result.old.locator} -> {result.new.locator}")
        elif result.status == "not found":
            print(f"not found: {result.old.locator}")
    print(f"{sum(r.status == 'works' for r in results)} of {len(results)} still work")
    if args.json:
        args.json.write_text(json.dumps([result.model_dump() for result in results]), "utf-8")
    if args.fix:
        for file, count in fix_files(results, args.fix).items():
            print(f"fixed {count} in {file}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)

    command = commands.add_parser("find", help="write a Page Object for a URL")
    command.add_argument("url")
    command.add_argument("--pages", type=int, default=1, help="also scan linked pages")
    command.add_argument("--out", type=Path, default=Path("pages"))
    command.add_argument("--limit", type=int, help="only the first elements of each page")
    command.add_argument("--images", action="store_true", help="save a picture of each element")
    command.set_defaults(run=find)

    command = commands.add_parser("repair", help="check a saved .json file against the live page")
    command.add_argument("file", type=Path, nargs="?", help="leave it out to see a demo")
    command.add_argument("--fix", type=Path, help="write the new locators in this test folder")
    command.add_argument("--json", type=Path, help="also save the results for another program")
    command.add_argument("--ai", action="store_true", help="ask Claude about the hard ones (paid)")
    command.set_defaults(run=fix)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
