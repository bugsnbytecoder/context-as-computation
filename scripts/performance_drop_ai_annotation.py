"""Validate committed Amendment 2 files. Does not open card text, mapping, or LongHealth."""

from __future__ import annotations

from cac.performance_drop_protocol import validate_amendment_2, validate_performance_drop_execution
from cac.paths import project_root


def main() -> int:
    amd = validate_amendment_2()
    exe = validate_performance_drop_execution()
    root = project_root()
    print(f"amendment_id={amd['amendment_id']}")
    print(f"amendment_version={amd['amendment_version']}")
    print(f"research_owner={amd['annotator']['research_owner']}")
    print(f"annotation_method={amd['annotator']['annotation_method']}")
    print(f"final_reviewer={amd['annotator']['final_reviewer']}")
    print(f"clinician_validated={amd['annotator']['clinician_validated']}")
    print(f"human_approved_for_use={amd['annotator']['human_approved_for_use']}")
    print(f"status={exe['performance_drop_protocol_status']}")
    print(f"root={root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
