import fs from 'fs'; import * as S from './node_modules/@scip-code/scip/dist/scip_pb.js'; import {fromBinary} from './node_modules/@bufbuild/protobuf/dist/esm/index.js';

const ix=fromBinary(S.IndexSchema,fs.readFileSync(process.argv[2])); const def=new Map();
for(const d of ix.documents)for(const o of d.occurrences)if((o.symbolRoles&1)&&!o.symbol.startsWith('local ')&&!def.has(o.symbol))def.set(o.symbol,[d.relativePath,o.range[0]+1]);
const out=[]; for(const d of ix.documents)for(const o of d.occurrences){if((o.symbolRoles&1)||o.symbol.startsWith('local '))continue;const t=def.get(o.symbol);if(t)out.push([d.relativePath,o.range[0]+1,o.range[1],t[0],t[1]].join('\t'))}
fs.writeFileSync(process.argv[3],out.join('\n')); console.log('documents',ix.documents.length,'defs',def.size,'refs',out.length); console.log(out.slice(0,3).join('\n'))
