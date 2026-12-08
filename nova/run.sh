#!/bin/bash
# Usage: run.sh /path/to/rom.nes — full SMB reverse-engineering pipeline
set -e
ROM="$1"
cd ~/workspace/mario-re
export JAVA_HOME=/home/hatch/workspace/rea-test/tools/jdk-25.0.5.1+2
export PATH=$JAVA_HOME/bin:$PATH
python3 check_rom.py "$ROM" ~/workspace/mario-re/extracted
mkdir -p ~/workspace/mario-re/ghidra-proj
~/workspace/rea-test/tools/ghidra_12.2_PUBLIC/support/analyzeHeadless ~/workspace/mario-re/ghidra-proj Mario \
  -import ~/workspace/mario-re/extracted/prg.bin -loader BinaryLoader -loader-baseAddr 0x8000 \
  -processor 6502:LE:16:default -scriptPath ~/workspace/mario-re \
  -postScript DumpListing.java ~/workspace/mario-re/mario-listing.txt -deleteProject
echo "DONE -> ~/workspace/mario-re/mario-listing.txt"
