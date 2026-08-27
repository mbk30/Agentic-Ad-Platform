#!/bin/bash
# Standard build, for a normal machine with internet access:
#   npm install
#   npm run build
#
# This produces frontend/dist/ (bundle.js + index.html + styles.css),
# a set of static files any web server can serve.
set -e
cd "$(dirname "$0")"
npm install
npm run build
echo "Built frontend/dist/ -- serve it with: npm run serve  (or any static file server)"
