import secrets
from pathlib import Path

GENERATED = ("DJANGO_SECRET_KEY", "CLINIC_API_TOKEN", "POSTGRES_PASSWORD")


def main() -> None:
    path = Path(".env")
    if not path.is_file():
        raise SystemExit(".env does not exist. Run make init-env.")
    lines = path.read_text().splitlines()
    replaced: list[str] = []
    updated: list[str] = []
    for line in lines:
        key, separator, value = line.partition("=")
        if separator and key in GENERATED and value == "changeme":
            length = {"DJANGO_SECRET_KEY": 48, "CLINIC_API_TOKEN": 32, "POSTGRES_PASSWORD": 24}[key]
            updated.append(f"{key}={secrets.token_urlsafe(length)}")
            replaced.append(key)
        else:
            updated.append(line)
    path.write_text("\n".join(updated) + "\n")
    if replaced:
        print("Generated values for " + ", ".join(replaced) + ".")
    else:
        print("No placeholder secrets were replaced.")


if __name__ == "__main__":
    main()
