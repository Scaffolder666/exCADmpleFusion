#!/bin/sh
# Copy the tutorial package next to the Dockerfile: the service writes and proves
# Blender lessons with its compiler (recording_to_lesson.py run). Run before deploying.
set -e
cd "$(dirname "$0")"
rm -rf bundle_src
mkdir -p bundle_src
cp -r ../../src/native_tutorial bundle_src/native_tutorial
find bundle_src -name __pycache__ -type d -prune -exec rm -rf {} +
