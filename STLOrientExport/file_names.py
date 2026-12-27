# ABOUTME: File naming rules: which name an exported part gets, and which path it is saved to when the
# ABOUTME: extension was left out of the name typed in the Save dialog.
import os
import re

DEFAULT_BODY_NAME = re.compile(r'Body\d+( \(\d+\))?')  # Body1, and Body1 (1) for a copy of it
VERSION = re.compile(r' v\d+$')
NOT_IN_FILE_NAMES = re.compile(r'[\\/:*?"<>|]')


def part_name(body_name, container_name):
    """The body's own name, or the container's when the body has a default name or is None, which
    stands for the whole component."""
    if body_name is None or DEFAULT_BODY_NAME.fullmatch(body_name):
        return container_name
    return body_name


def without_version(design_name):
    """A saved design's name as shown in the Data Panel: Fusion adds its version to it."""
    return VERSION.sub('', design_name)


def safe_file_name(name):
    """name with the characters that Windows or macOS won't take in a file name replaced."""
    return NOT_IN_FILE_NAMES.sub('_', name).rstrip('. ')


def with_extension(path, extension):
    return path if path.lower().endswith(extension) else path + extension


def confirmed_path(chosen, extension, ask_replace):
    """The path to save to, or None to save nothing. The Save dialog asks before replacing the file
    it was given, so ask_replace, which takes a file's name, is only called when adding the
    extension leads to another file that exists."""
    path = with_extension(chosen, extension)
    if path != chosen and os.path.exists(path) and not ask_replace(os.path.basename(path)):
        return None
    return path
