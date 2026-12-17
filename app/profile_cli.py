"""Local BATMAN profile management; run with the desktop application closed."""
import argparse
import json
from dataclasses import asdict
from core.active_profile import get_active_profile, select_profile
from core.assistant_profiles import initialize_profiles
from core.profile_editor import edit_profile


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('list')
    commands.add_parser('active')
    select = commands.add_parser('select')
    select.add_argument('id')
    edit = commands.add_parser('edit')
    edit.add_argument('id')
    edit.add_argument('--name')
    edit.add_argument('--persona')
    args = parser.parse_args(argv)
    try:
        if args.command == 'list':
            result = [asdict(p) for p in initialize_profiles().values()]
        elif args.command == 'active':
            result = asdict(get_active_profile())
        elif args.command == 'select':
            result = asdict(select_profile(args.id))
        else:
            changes = {}
            if args.name is not None:
                changes['display_name'] = args.name
            if args.persona is not None:
                changes['persona'] = args.persona
            if not changes:
                parser.error('edit requires --name or --persona')
            result = asdict(edit_profile(args.id, **changes))
    except (ValueError, TypeError, OSError, RuntimeError) as exc:
        parser.exit(2, f'Profile error: {exc}\n')
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
