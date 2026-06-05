#!/usr/bin/env python3
"""
KiCad Symbol Pin Multiplexer Converter

Converts HPM-style pin multiplexing format (all functions in name separated by '/')
to STM32H7-style format (main name + alternate entries).

Supports both KiCad v7 compact format and KiCad v10 expanded format.
"""

import argparse
import os
import re
import shutil
import sys


def parse_pin_header_compact(line):
    """Parse the compact pin definition header line."""
    m = re.match(
        r'^(\s*)\(pin\s+(\S+)\s+(\S+)\s+\(at\s+([^)]+)\)\s+\(length\s+([^)]+)',
        line
    )
    if not m:
        return None
    return {
        'indent': m.group(1),
        'direction': m.group(2),
        'pin_type': m.group(3),
        'at_coords': m.group(4),
        'length': m.group(5),
    }


def parse_name_line_compact(line):
    """Parse the compact name attribute line."""
    m = re.match(
        r'^(\s*)\(name\s+"([^"]+)"\s+\(effects\s+\(font\s+\(size\s+([-\d.]+)\s+([-\d.]+)\)\)\)\)',
        line
    )
    if not m:
        return None
    return {
        'indent': m.group(1),
        'full_name': m.group(2),
        'size_x': m.group(3),
        'size_y': m.group(4),
    }


def parse_number_line_compact(line):
    """Parse the compact number attribute line."""
    m = re.match(
        r'^(\s*)\(number\s+"([^"]+)"\s+\(effects\s+\(font\s+\(size\s+([-\d.]+)\s+([-\d.]+)\)\)\)\)',
        line
    )
    if not m:
        return None
    return {
        'indent': m.group(1),
        'number': m.group(2),
        'size_x': m.group(3),
        'size_y': m.group(4),
    }


def build_pin_block_compact(base_indent, inner_indent, direction, pin_type,
                            at_coords, length, main_name, number,
                            size_x, size_y, alternates):
    """Build a new multi-line pin block in STM32H7 style."""
    lines = []
    lines.append(f"{base_indent}(pin {direction} {pin_type}")
    lines.append(f"{inner_indent}(at {at_coords})")
    lines.append(f"{inner_indent}(length {length})")
    lines.append(f"{inner_indent}(name \"{main_name}\"")
    lines.append(f"{inner_indent}  (effects")
    lines.append(f"{inner_indent}    (font")
    lines.append(f"{inner_indent}      (size {size_x} {size_y})")
    lines.append(f"{inner_indent}    )")
    lines.append(f"{inner_indent}  )")
    lines.append(f"{inner_indent})")
    lines.append(f"{inner_indent}(number \"{number}\"")
    lines.append(f"{inner_indent}  (effects")
    lines.append(f"{inner_indent}    (font")
    lines.append(f"{inner_indent}      (size {size_x} {size_y})")
    lines.append(f"{inner_indent}    )")
    lines.append(f"{inner_indent}  )")
    lines.append(f"{inner_indent})")

    for alt in alternates:
        lines.append(f"{inner_indent}(alternate \"{alt}\" {direction} {pin_type})")

    lines.append(f"{base_indent})")
    return lines


def process_compact_pin(lines, start_idx):
    """Process a compact 4-line pin block."""
    if start_idx + 3 >= len(lines):
        return None, start_idx, 0, 0

    pin_lines = lines[start_idx:start_idx + 4]

    header_info = parse_pin_header_compact(pin_lines[0].rstrip('\n'))
    if not header_info:
        return None, start_idx, 0, 0

    name_info = parse_name_line_compact(pin_lines[1].rstrip('\n'))
    if not name_info:
        return None, start_idx, 0, 0

    num_info = parse_number_line_compact(pin_lines[2].rstrip('\n'))
    if not num_info:
        return None, start_idx, 0, 0

    parts = name_info['full_name'].split('/')
    main_name = parts[0]
    alternates = [a.strip() for a in parts[1:] if a.strip()]

    new_block = build_pin_block_compact(
        base_indent=header_info['indent'],
        inner_indent=name_info['indent'],
        direction=header_info['direction'],
        pin_type=header_info['pin_type'],
        at_coords=header_info['at_coords'],
        length=header_info['length'],
        main_name=main_name,
        number=num_info['number'],
        size_x=name_info['size_x'],
        size_y=name_info['size_y'],
        alternates=alternates,
    )

    return [l + '\n' for l in new_block], start_idx + 4, 1, len(alternates)


def process_expanded_pin(lines, start_idx):
    """Process an expanded multi-line pin block."""
    header_line = lines[start_idx]
    base_indent_len = len(header_line) - len(header_line.lstrip())

    # Find the closing ) of the pin block
    end_idx = start_idx + 1
    while end_idx < len(lines):
        line = lines[end_idx]
        stripped = line.strip()
        line_indent = len(line) - len(line.lstrip())
        if stripped == ')' and line_indent == base_indent_len:
            break
        end_idx += 1

    if end_idx >= len(lines):
        return None, len(lines), 0, 0

    pin_block = [line.rstrip('\n') for line in lines[start_idx:end_idx + 1]]

    # Check if already has alternate
    for line in pin_block:
        if line.strip().startswith('(alternate '):
            return [l + '\n' for l in pin_block], end_idx + 1, 0, 0

    # Parse header for direction and type
    header = pin_block[0].strip()
    parts = header.split()
    if len(parts) < 3:
        return None, end_idx + 1, 0, 0
    direction = parts[1]
    pin_type = parts[2]

    # Find and process name line
    for idx, line in enumerate(pin_block):
        stripped = line.strip()
        if stripped.startswith('(name '):
            m = re.match(r'^(\s*)\(name\s+"([^"]+)"', line)
            if m:
                name_indent = m.group(1)
                full_name = m.group(2)

                if '/' not in full_name:
                    return [l + '\n' for l in pin_block], end_idx + 1, 0, 0

                parts_name = full_name.split('/')
                main_name = parts_name[0]
                alternates = [a.strip() for a in parts_name[1:] if a.strip()]

                # Replace name line
                pin_block[idx] = f'{name_indent}(name "{main_name}"'

                # Build alternate lines
                alt_lines = []
                for alt in alternates:
                    alt_lines.append(
                        f'{name_indent}(alternate "{alt}" {direction} {pin_type})'
                    )

                # Insert before the closing )
                pin_block = pin_block[:-1] + alt_lines + [pin_block[-1]]

                return [l + '\n' for l in pin_block], end_idx + 1, 1, len(alternates)

    return None, end_idx + 1, 0, 0


def convert_file(input_file, output_file):
    """Main conversion function."""
    with open(input_file, 'r') as f:
        lines = f.readlines()

    output_lines = []
    i = 0
    modified_pins = 0
    pins_with_alternate = 0
    total_alternates = 0
    errors = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()

        if stripped.startswith('(pin '):
            # Detect format: compact has (at on same line
            header = stripped
            is_compact = '(at ' in header

            if is_compact:
                result, next_idx, mod, alts = process_compact_pin(lines, i)
            else:
                result, next_idx, mod, alts = process_expanded_pin(lines, i)

            if result is not None:
                output_lines.extend(result)
                modified_pins += mod
                if alts > 0:
                    pins_with_alternate += 1
                    total_alternates += alts
                i = next_idx
            else:
                if is_compact:
                    # For compact, consume 4 lines as fallback
                    if i + 3 < len(lines):
                        print(
                            f"Warning: could not parse compact pin block at line {i + 1}: "
                            f"{lines[i].strip()}",
                            file=sys.stderr,
                        )
                        output_lines.extend(lines[i:i + 4])
                        errors += 1
                        i += 4
                    else:
                        output_lines.extend(lines[i:])
                        break
                else:
                    # For expanded, consume the block as fallback
                    base_indent = len(line) - len(line.lstrip())
                    j = i + 1
                    while j < len(lines):
                        l = lines[j]
                        if l.strip() == ')' and len(l) - len(l.lstrip()) == base_indent:
                            break
                        j += 1
                    if j >= len(lines):
                        print(
                            f"Warning: unclosed pin block at line {i + 1}: "
                            f"{lines[i].strip()}",
                            file=sys.stderr,
                        )
                        output_lines.extend(lines[i:])
                        errors += 1
                        break
                    print(
                        f"Warning: could not process expanded pin block at line {i + 1}: "
                        f"{lines[i].strip()}",
                        file=sys.stderr,
                    )
                    output_lines.extend(lines[i:j + 1])
                    errors += 1
                    i = j + 1
        else:
            output_lines.append(line)
            i += 1

    with open(output_file, 'w') as f:
        f.writelines(output_lines)

    return {
        'modified_pins': modified_pins,
        'pins_with_alternate': pins_with_alternate,
        'total_alternates': total_alternates,
        'errors': errors,
    }


def main():
    parser = argparse.ArgumentParser(
        description='Convert KiCad symbol pin multiplexing format'
    )
    parser.add_argument('input', help='Input .kicad_sym file')
    parser.add_argument('output', nargs='?', help='Output file (default: overwrite input)')
    parser.add_argument('--backup', '-b', action='store_true',
                        help='Create .bak backup before converting')
    args = parser.parse_args()

    input_file = args.input
    output_file = args.output if args.output else input_file

    if not os.path.isfile(input_file):
        print(f"Error: Input file not found: {input_file}", file=sys.stderr)
        sys.exit(1)

    if args.backup:
        backup_file = input_file + '.bak'
        try:
            shutil.copy2(input_file, backup_file)
            print(f"Backup created: {backup_file}")
        except OSError as e:
            print(f"Error creating backup: {e}", file=sys.stderr)
            sys.exit(1)

    try:
        stats = convert_file(input_file, output_file)
    except OSError as e:
        print(f"Error processing file: {e}", file=sys.stderr)
        sys.exit(1)

    print("=" * 50)
    print("Conversion completed successfully!")
    print(f"Total pins processed:     {stats['modified_pins']}")
    print(f"Pins with alternates:     {stats['pins_with_alternate']}")
    print(f"Total alternate entries:  {stats['total_alternates']}")
    if stats['errors'] > 0:
        print(f"Warnings/errors:          {stats['errors']}")
    print(f"Output file:              {output_file}")
    print("=" * 50)


if __name__ == '__main__':
    main()
