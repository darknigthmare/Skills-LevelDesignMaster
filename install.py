"""Installer Level Design Master dans un projet, sans remplacer de fichiers."""
import argparse
import shutil
import stat
from pathlib import Path


SKILL = Path("skills", "level-design-master")
AGENTS = {"codex": ".agents", "claude": ".claude"}
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


def mode(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Lien ou jonction refusé — {path}")
    return info.st_mode


def existing_dir(path):
    for part in (*reversed(path.parents), path):
        try:
            if not stat.S_ISDIR(mode(part)):
                raise ValueError(f"Dossier attendu — {part}")
        except FileNotFoundError:
            return False
    return True


def snapshot(root):
    """Comparer aussi les dossiers vides, sans suivre les liens."""
    entries = {}

    def visit(folder):
        for item in folder.iterdir():
            kind = mode(item)
            if IGNORE(folder, [item.name]):
                continue
            key = item.relative_to(root)
            if stat.S_ISDIR(kind):
                entries[key] = None
                visit(item)
            elif stat.S_ISREG(kind):
                entries[key] = item.read_bytes()
            else:
                raise ValueError(f"Fichier spécial refusé — {item}")

    visit(root)
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Racine d’un projet existant")
    parser.add_argument("--agent", choices=[*AGENTS, "both"], default="both")
    parser.add_argument("--mode", choices=["linked", "snapshot"], default="linked",
                        help="Renvoi à main (défaut) ou copie autonome à révision fixe")
    parser.add_argument("--dry-run", action="store_true", help="Vérifier sans écrire")
    args = parser.parse_args()
    try:
        project = args.project.expanduser().absolute()
        root = Path(__file__).absolute().parent
        source = (root / "distribution" / SKILL.name if args.mode == "linked"
                  else root / AGENTS["codex"] / SKILL)
        if not existing_dir(project):
            raise ValueError(f"Projet introuvable — {project}")
        if not existing_dir(source) or not (files := snapshot(source)).get(Path("SKILL.md")):
            raise ValueError(f"Source incomplète — {source}")
        if args.mode == "linked" and set(files) != {Path("SKILL.md")}:
            raise ValueError("Le renvoi doit contenir uniquement SKILL.md")

        # Examiner toutes les destinations avant la première écriture.
        pending = []
        for agent, base in AGENTS.items():
            if args.agent not in (agent, "both"):
                continue
            target = project / base / SKILL
            if not existing_dir(target):
                pending.append(target)
            elif snapshot(target) == files:
                print(f"Identique — {target}")
            else:
                raise ValueError(f"Conflit, installation existante préservée — {target}")

        for target in pending:
            if args.dry_run:
                print(f"À installer — {target}")
            else:
                shutil.copytree(source, target, ignore=IGNORE, dirs_exist_ok=False)
                print(f"Installé — {target}")
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Erreur — {exc}\n")


if __name__ == "__main__":
    main()
