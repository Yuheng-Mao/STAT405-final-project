#!/bin/bash
# Remove files written by HTCondor and by this code (keeps starMeans).
rm -f starMeans.dag.lib.err starMeans.dag.*.out starMeans.dag.*.log starMeans.dag.condor.sub starMeans.dag.metrics starMeans.dag.dagman.*
rm -f log/*.log error/*.err output/*.out
rm -f fileList *.sums
