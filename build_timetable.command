#!/usr/bin/env bash
# Double-click (Mac) or run ./build_timetable.command (Linux) to build a
# timetable from Timetable_Questionnaire.xlsx. Pass another .xlsx path to use it.
cd "$(dirname "$0")" || exit 1
Q="${1:-Timetable_Questionnaire.xlsx}"

pause() { printf '\nPress Enter to close...'; read -r _; }

if [ ! -x .venv/bin/python ]; then
  echo "First run: setting things up. This happens once and needs internet..."
  PY=""
  for c in python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then PY="$c"; break; fi
  done
  if [ -z "$PY" ]; then
    echo "Python 3.10 or newer is needed. Install it from https://www.python.org/downloads/ and run this again."
    pause; exit 1
  fi
  "$PY" -m venv .venv && .venv/bin/python -m pip install --quiet --upgrade pip \
    && .venv/bin/python -m pip install --quiet -e . || { echo "Setup failed. Read the messages above."; pause; exit 1; }
fi

echo "Building your timetable from \"$Q\" ..."
echo
if .venv/bin/python -m timetable_builder from-questionnaire --input "$Q" --out output --open; then
  echo
  echo "Done. Your timetable is open in the browser. The spreadsheet is in the output folder."
else
  echo
  echo "The timetable was not built. Fix the questionnaire as described above, save it, and run this again."
  pause; exit 1
fi
pause
