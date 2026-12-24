#!/usr/bin/env bash
# Run from anywhere inside your repo, after SSH commit signing is set up.
set -euo pipefail
cd "$(dirname "$0")"
sha256sum -c SHA256SUMS
git add .gitattributes 2027-02-14-plan.md SHA256SUMS sign-and-stamp.sh
git commit -S -m "Verisart 14 Feb 2027: signed plan record"
git verify-commit HEAD
git rev-parse HEAD > plan-commit.txt
ots stamp plan-commit.txt
git add plan-commit.txt plan-commit.txt.ots
git commit -S -m "Add OpenTimestamps proof for plan record"
echo "Done. Review with 'git log -2 --show-signature', then run 'git push'."
