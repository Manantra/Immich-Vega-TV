// SPDX-License-Identifier: GPL-3.0-only
// Configure the generated native project, preserving its existing manifest and package.
const fs = require('node:fs');
const pkgPath = 'package.json';
const manifestPath = 'manifest.toml';
const p = JSON.parse(fs.readFileSync(pkgPath,'utf8'));
const media = '@amazon-devices/react-native-w3cmedia';
const version = '~2.3.2';
p.dependencies ??= {};
if (p.dependencies[media] && p.dependencies[media] !== version)
  throw new Error('Conflicting W3C media dependency; inspect SDK compatibility');
p.dependencies[media] = version;
let manifest = fs.readFileSync(manifestPath,'utf8');
const entries = {
  'wants.service': [
    'com.amazon.mediametrics.service','com.amazon.media.server',
    'com.amazon.gipc.uuid.*','com.amazon.media.playersession.service',
    'com.amazon.mediabuffer.service','com.amazon.mediatransform.service',
    'com.amazon.audio.stream','com.amazon.audio.control',
  ],
  'wants.privilege': ['com.amazon.devconf.privilege.accessibility'],
  'offers.service': ['com.amazon.gipc.uuid.*'],
};
for (const [table,ids] of Object.entries(entries)) {
  const blocks = manifest.split(/(?=^\s*\[)/m);
  const existing = blocks.filter(b=>b.trimStart().startsWith('[['+table+']]'));
  for(const id of ids) {
    if(existing.some(b=>b.split(/\r?\n/).some(line=>{
      const match=line.match(/^\s*id\s*=\s*["']([^"']+)["']/);
      return match?.[1]===id;
    })))continue;
    manifest += '\n[['+table+']]\nid = '+JSON.stringify(id)+'\n';
  }
}
fs.writeFileSync(pkgPath,JSON.stringify(p,null,2)+'\n');
fs.writeFileSync(manifestPath,manifest);
