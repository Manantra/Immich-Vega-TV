// SPDX-License-Identifier: GPL-3.0-only
// Audit the generated manifest of system bundles, not merely package.json ranges.
const fs = require('node:fs');
const path = require('node:path');
const mode = process.argv[2], file = process.argv[3];
if (!file || !['lock','bundle'].includes(mode)) throw new Error('Usage: node check-runtime.cjs lock|bundle FILE');
const data = JSON.parse(fs.readFileSync(file, 'utf8'));
const legacy = [];
if (mode === 'lock') {
  if (!data.packages) throw new Error('Expected npm lockfile with packages');
  for (const [location, pkg] of Object.entries(data.packages)) {
    const name = pkg.name || location.split('node_modules/').pop();
    if (!name || !name.startsWith('@amazon-devices/')) continue;
    if (/react-native|kepler|media/.test(name)) {
      console.log(name + '@' + (pkg.version || '?'));
    }
    if (name === '@amazon-devices/react-native-kepler' && /^2\./.test(pkg.version || '') && !pkg.dev) legacy.push(location);
  }
} else {
  const serialized = JSON.stringify(data);
  const names = [...new Set(serialized.match(/(?:index\.)?amzn__react-native-kepler-\d+(?:\.hermes\.bundle)?/g) || [])];
  console.log('Packaged React Native system bundles:', names.join(', ') || '(no recognizable names)');
  if (/amzn__react-native-kepler-2(?:[^0-9]|$)/.test(serialized)) legacy.push(path.basename(file));
}
if (legacy.length) {
  console.error('RN 0.72 runtime detected in the RN 0.83 project:', legacy.join(', '));
  process.exitCode = 1;
}
