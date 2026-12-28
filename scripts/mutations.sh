#!/bin/sh
set -eu
tools="$PWD/.local/tools"
if [ -x "$tools/amazon-corretto-21.jdk/Contents/Home/bin/java" ]; then
  export JAVA_HOME="$tools/amazon-corretto-21.jdk/Contents/Home"
fi
export PATH="$tools/apache-maven-3.9.11/bin:$PATH"
mkdir -p .local
build=$(mktemp -d "$PWD/.local/pit.XXXXXXXX")
echo "Fresh PIT output · $build/pit-reports"
mvn -B -ntp -f examples/java/pom.xml "-Dmaven.repo.local=$tools/m2" "-Dri.build=$build" -Dtest=LegacyReceiptTest test org.pitest:pitest-maven:mutationCoverage
.venv/bin/python -m assurance.gates pit "$build/pit-reports/mutations.xml"
