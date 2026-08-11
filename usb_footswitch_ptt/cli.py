"""Command line interface for usb-footswitch-ptt."""

import argparse
import asyncio
import logging
from pathlib import Path
import sys
from . import __version__
from .config import Config, DEFAULT_CONFIG_PATH
from .daemon import PttDaemon
from .key_listener import list_input_devices
from .systemd import install_service, status_service, uninstall_service


def setup_logging(level_name: str) -> None:
    """Configure python logging format and level."""
    level = getattr(logging, level_name.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="usb-footswitch-ptt: Linux user daemon for USB footswitch rigctld PTT control"
    )
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help=f"Path to YAML configuration file (default: {DEFAULT_CONFIG_PATH})",
    )
    parser.add_argument(
        "-l",
        "--list-devices",
        action="store_true",
        help="List available input device names and paths for configuration",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Run interactively in foreground printing key events and PTT triggers",
    )
    parser.add_argument(
        "--install-service",
        action="store_true",
        help="Install and enable systemd user service",
    )
    parser.add_argument(
        "--uninstall-service",
        action="store_true",
        help="Disable and remove systemd user service",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Display status of systemd user service",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"usb-footswitch-ptt {__version__}",
    )

    args = parser.parse_args()

    if args.list_devices:
        devices = list_input_devices()
        print("Available Input Devices:")
        print("------------------------")
        if not devices:
            print("No input devices found or permission denied (ensure user is in 'input' group).")
        else:
            for path, name, is_kbd in devices:
                kbd_str = " [Keyboard/Footswitch]" if is_kbd else ""
                print(f"  {path:<20} {name}{kbd_str}")
        sys.exit(0)

    if args.install_service:
        success = install_service()
        sys.exit(0 if success else 1)

    if args.uninstall_service:
        success = uninstall_service()
        sys.exit(0 if success else 1)

    if args.status:
        status_service()
        sys.exit(0)

    # Load configuration
    try:
        config = Config.load(args.config)
    except Exception as e:
        print(f"Error loading configuration from {args.config}: {e}", file=sys.stderr)
        sys.exit(1)

    if args.test:
        config.log_level = "DEBUG"

    setup_logging(config.log_level)

    # Start daemon
    daemon = PttDaemon(config=config, test_mode=args.test)
    try:
        asyncio.run(daemon.run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
