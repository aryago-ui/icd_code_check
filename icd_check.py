"""CLI entry point for interactive ICD code lookups.

All business logic lives in the icd_code_check package;
this module simply provides the interactive prompt.
"""

from icd_code_check import codes_to_labels, is_CMS_ICD, is_RxHCC_ICD


def main() -> None:
    while True:
        raw_input_str = input(
            "\nEnter ICD code(s) (comma separated, or press Enter to quit): "
        ).strip()
        if not raw_input_str:
            print("Exiting...")
            break

        codes = [c.strip() for c in raw_input_str.split(",") if c.strip()]

        if len(codes) == 1:
            code = codes[0]
            cms = is_CMS_ICD(code)
            rx = is_RxHCC_ICD(code)
            print(f"Is CMS?   {cms}")
            print(f"Is RxHCC? {rx}")
        else:
            labels = codes_to_labels(codes)
            for c, label in zip(codes, labels):
                print(f"{c} → {label}")


if __name__ == "__main__":
    main()
