#!/bin/sh
set -eu
tools="$PWD/.local/tools"
if [ -x "$tools/amazon-corretto-21.jdk/Contents/Home/bin/java" ]; then
  export JAVA_HOME="$tools/amazon-corretto-21.jdk/Contents/Home"
fi
export PATH="$tools/apache-maven-3.9.11/bin:$PATH"
exec .venv/bin/python -m assurance.runner java
