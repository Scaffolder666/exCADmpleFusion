#!/bin/sh
# Copy the tutorial package and the player's build script next to the Dockerfile:
# the service writes and proves Blender lessons with the compiler
# (recording_to_lesson.py run) and screens the installed player (capture_view.py).
# Run before deploying.
set -e
cd "$(dirname "$0")"
rm -rf bundle_src
mkdir -p bundle_src/src bundle_src/puree_ui bundle_src/tools
cp -r ../csg_first bundle_src/tools/csg_first          # STEP files
cp -r ../../src/native_tutorial bundle_src/src/native_tutorial
cp ../../puree_ui/*.py bundle_src/puree_ui/
cp -r ../../puree_ui/extension bundle_src/puree_ui/extension
find bundle_src -name __pycache__ -type d -prune -exec rm -rf {} +
