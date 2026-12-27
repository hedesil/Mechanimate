#!/bin/bash
# Puts the files of this case in the empty workspace.
set -e
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cp -r "$here/files/." .
