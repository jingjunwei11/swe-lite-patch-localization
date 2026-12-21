"""Adapted from fishmingyu/OrcaLoca, dataset/parse_golden_patch.py.
Upstream cbaf265f87c3b046c658727ca1c6601a985f8443, copyright 2025 Leo Yu.
MIT license in LICENSE.OrcaLoca. Keep upstream range handling, including
the missing final flush and bound-method test, for reproducibility.
The data class replaces pydantic. The caller handles file IO and ASTs.
"""
from dataclasses import dataclass
from typing import List

import unidiff


@dataclass(frozen=True)
class SrcRange:
    lineno: int
    end_lineno: int
    is_pure_addition: bool
    is_global_addition: bool


def get_src_range_from_hunk(
    hunk: unidiff.patch.Hunk, dbg: bool = False
) -> List[SrcRange]:
    idx = hunk.source_start
    last_unchanged_idx = idx
    last_unchanged_nonblank_idx = idx
    modified_lines = []
    src_ranges = []
    found_removal = False
    is_global_addition = False
    got_first_addition = False
    for line in hunk:
        if line.is_added:
            if found_removal:
                modified_lines.append(last_unchanged_idx + 1)
            else:
                modified_lines.append(last_unchanged_nonblank_idx)
                if line.value.strip:
                    if (line.value.lstrip() == line.value) and (not got_first_addition):
                        is_global_addition = True
                    got_first_addition = True
            continue
        if line.is_removed:
            modified_lines.append(idx)
            found_removal = True
        else:
            if modified_lines:
                if dbg:
                    print(modified_lines)
                modified_lines = sorted(modified_lines)
                assert not (found_removal and is_global_addition)
                src_ranges.append(
                    SrcRange(
                        lineno=modified_lines[0],
                        end_lineno=modified_lines[-1],
                        is_pure_addition=not found_removal,
                        is_global_addition=is_global_addition,
                    )
                )
                modified_lines = []
            if line.value.strip():
                last_unchanged_nonblank_idx = idx
            last_unchanged_idx = idx
            found_removal = False
            is_global_addition = False
            got_first_addition = False

        idx += 1
    return src_ranges
