#!/bin/bash
cd ~/lerna
rm -rf out/studio out/life out/seq
./blender/blender -b --python life.py -- spp=256 > life.log 2>&1
./blender/blender -b --python studio.py -- spp=256 > studio.log 2>&1
./blender/blender -b --python seq.py -- spp=64 ox=1 json=1 > seq.log 2>&1
echo TOATE > done.log
