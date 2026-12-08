import re
import textwrap


def wrap(text, width, max_lines=4):
    """Wrap a label onto several lines, for plot titles and ticks"""
    if max_lines:
        lines = textwrap.wrap(str(text), width, max_lines=max_lines, placeholder=' ...')
    else:
        lines = textwrap.wrap(str(text), width)
    # empty text gives no lines at all
    return '\n'.join(lines) or str(text)


def axis_title(label, limit=40):
    if len(label) > 2 * limit:
        # far too long, so first try without anything in brackets
        shorter = re.sub(r'\s*\([^()]*\)', '', label).strip()
        if shorter:
            label = shorter
    return wrap(label, limit, max_lines=3)
