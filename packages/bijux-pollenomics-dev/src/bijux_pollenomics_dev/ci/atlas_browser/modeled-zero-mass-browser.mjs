// Verify actual modeled downloads for the two affected 350–700 BP country frames.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {createServer} from 'node:http';
import {mkdir, readFile, readdir, writeFile} from 'node:fs/promises';
import {extname, join, relative, resolve} from 'node:path';
import {gunzipSync} from 'node:zlib';
import {connectCdp, debuggerEndpoint, evaluate, launchChromium} from './browser-transport.mjs';

const [candidateArg, sensitivityArg, outputArg, browserBinary] = process.argv.slice(2);
if (!candidateArg || !sensitivityArg || !outputArg || !browserBinary) throw Error('candidate, sensitivity, output and browser required');
const candidate = resolve(candidateArg), sensitivity = resolve(sensitivityArg), output = resolve(outputArg);
const generationBytes = await readFile(join(candidate, 'generation.json'));
const generation = JSON.parse(generationBytes);
if (generation.schema_version !== 'atlas-modeled-panel-current-projection.v1') throw Error('current projection candidate required');
const reportBytes = await readFile(join(sensitivity, 'report.json'));
const report = JSON.parse(reportBytes);
const csv = await readFile(join(sensitivity, 'panels.csv'));
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
if (report.schema_version !== 'landclim-modeled-panels-zero-mass-excluded.v1' || report.csv_sha256 !== digest(csv)) throw Error('sensitivity identity differs');
for (const input of report.inputs) {
  if (generation.inputs_sha256[input.path] !== input.sha256) throw Error('candidate and sensitivity source identities differ');
}
const sourceById = new Map();
for (const name of await readdir(candidate)) {
  if (!name.includes('.atlas-nodes.')) continue;
  const script = await readFile(join(candidate,name),'utf8');
  const marker = 'globalThis.__BIJUX_ATLAS_RAW_CHUNKS__.push(';
  const envelope = JSON.parse(script.slice(script.indexOf(marker)+marker.length,-3));
  const raw = envelope.payload_encoding === 'gzip_base64' ? gunzipSync(Buffer.from(envelope.payload_gzip_base64,'base64')) : Buffer.from(envelope.payload_json);
  if(digest(raw)!==envelope.payload_sha256) throw Error('candidate chunk identity differs');
  for(const feature of JSON.parse(raw).features) {
    const id=feature.properties.record_id;
    if(sourceById.has(id)) assert.deepEqual(sourceById.get(id),feature);
    sourceById.set(id,feature);
  }
}
if(sourceById.size!==1875) throw Error('candidate source population differs');
// Python's JSON number representation is part of the existing record_digest contract.
const canonicalDigestCode = `
import base64, gzip, hashlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1]); indexed = {}
for path in sorted(root.glob('*.atlas-nodes.*')):
    text = path.read_text(); marker = 'globalThis.__BIJUX_ATLAS_RAW_CHUNKS__.push('
    envelope = json.loads(text[text.index(marker)+len(marker):-3])
    raw = gzip.decompress(base64.b64decode(envelope['payload_gzip_base64'])) if envelope['payload_encoding']=='gzip_base64' else envelope['payload_json'].encode()
    if hashlib.sha256(raw).hexdigest() != envelope['payload_sha256']: raise ValueError('chunk hash')
    payload = json.loads(raw); indexes = payload['feature_indexes']; features = payload['features']
    if len(indexes) != len(features): raise ValueError('chunk cardinality')
    for index, feature in zip(indexes, features):
        if index in indexed and indexed[index] != feature: raise ValueError('duplicate index differs')
        indexed[index] = feature
records = [indexed[index] for index in sorted(indexed)]
if len(records) != 1875: raise ValueError('record population')
print(hashlib.sha256(json.dumps(records,sort_keys=True,separators=(',',':')).encode()).hexdigest())
`;
const projectedDigest = execFileSync(process.env.BIJUX_PYTHON || 'python3',['-c',canonicalDigestCode,candidate],{encoding:'utf8',timeout:30000}).trim();
if(projectedDigest!==generation.current_projected_feature_sha256) throw Error('current projected feature identity differs');
const [header, ...lines] = csv.toString().trim().split('\n');
const columns = header.split(',');
const panels = lines.map(line => Object.fromEntries(line.split(',').map((value,index)=>[columns[index],value])));
if (panels.length !== 400) throw Error('sensitivity row count differs');
if (relative(resolve('artifacts'),output).startsWith('..')) throw Error('output must be under repository artifacts');
await mkdir(output, {recursive:false});
const profile = join(output, 'browser-profile'); await mkdir(profile);
const served = new Map();
const server = createServer(async (request,response) => {
  const path = resolve(candidate, `.${decodeURIComponent(new URL(request.url,'http://localhost').pathname)}`);
  if (relative(candidate,path).startsWith('..')) return response.writeHead(403).end();
  try { const raw = await readFile(path); const name=relative(candidate,path), sha=digest(raw); if(served.has(name) && served.get(name)!==sha) throw Error('served file changed'); served.set(name,sha); response.writeHead(200, {'Content-Type':{'.html':'text/html','.js':'application/javascript','.css':'text/css','.png':'image/png'}[extname(path)] || 'application/octet-stream','Cache-Control':'no-store'}).end(raw); }
  catch { response.writeHead(404).end(); }
});
await new Promise(accept => server.listen(0,'127.0.0.1',accept));
let runtime, cdp;
const receipt = {
  schema_version:'atlas-modeled-zero-mass-browser.v1',status:'FAIL',scientific_admission:false,scenarios:[],runtime_errors:[],
  identity_scope:'Captured file hashes and browser version bind this execution; they do not authenticate source authority or the full runtime.',
  inputs_sha256:{candidate_generation:digest(generationBytes),sensitivity_report:digest(reportBytes),sensitivity_csv:digest(csv),verifier:digest(await readFile(fileURLToPath(import.meta.url))),browser_transport:digest(await readFile(fileURLToPath(new URL('./browser-transport.mjs',import.meta.url))))},
  current_projected_feature_sha256:projectedDigest,
  node:{version:process.version,executable:process.execPath},
  browser_executable:browserBinary,
  browser_executable_sha256:digest(await readFile(browserBinary)),
};
try {
  runtime = await launchChromium(browserBinary,profile,['--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']);
  const endpoint = new URL(await debuggerEndpoint(runtime.browser,20000)); endpoint.protocol='http:'; endpoint.pathname='';
  const target = await (await fetch(`${endpoint.origin}/json/new?about:blank`,{method:'PUT'})).json();
  cdp = await connectCdp(target.webSocketDebuggerUrl);
  cdp.onEvent(event => {if(event.method==='Runtime.exceptionThrown') receipt.runtime_errors.push(event.params.exceptionDetails);});
  receipt.browser = await cdp.send('Browser.getVersion');
  await cdp.send('Page.enable'); await cdp.send('Runtime.enable');
  const wait = async (expression) => { const deadline=Date.now()+30000; while(Date.now()<deadline) {if(await evaluate(cdp,expression))return; await new Promise(done=>setTimeout(done,100));} throw Error('browser readiness timed out'); };
  for(const [country, expectedId] of [['Sweden','937075:1336:350-700-bp'],['Finland','937075:1038:350-700-bp']]) {
    const hash = new URLSearchParams({basemap:'none',countries:country,modeled_context:'350-700 BP',modeled_family:'source_land_cover_types',modeled_metric:'OL'});
    const previousOrigin = await evaluate(cdp,'performance.timeOrigin');
    await cdp.send('Page.navigate',{url:`http://127.0.0.1:${server.address().port}/index.html#${hash}`});
    await wait(`performance.timeOrigin !== ${previousOrigin}`);
    await wait("globalThis.BijuxPollenomicsAtlasCapture?.snapshot().ready === true && !document.getElementById('modeled-context-download').disabled");
    const state = await evaluate(cdp,"({status:document.getElementById('modeled-context-state').textContent,legend:document.getElementById('modeled-context-legend').innerHTML,snapshot:BijuxPollenomicsAtlasCapture.snapshot()})");
    assert.ok(state.status.includes('1/') && state.status.includes('have zero total source taxon mass'));
    assert.ok(state.legend.includes('No pollen data or zero total source taxon mass'));
    const downloads = join(output,`download-${country}`); await mkdir(downloads);
    await cdp.send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:downloads});
    await evaluate(cdp,"document.getElementById('modeled-context-download').click()");
    let path; const deadline=Date.now()+20000;
    while(Date.now()<deadline) {const files=(await readdir(downloads)).filter(name=>!name.endsWith('.crdownload'));if(files.length===1){path=join(downloads,files[0]);break;}await new Promise(done=>setTimeout(done,50));}
    if(!path) throw Error('download timed out');
    const bytes=await readFile(path), frame=JSON.parse(bytes), features=frame.features;
    const expected=[...sourceById.values()].filter(f=>f.properties.country===country && f.properties.time_label==='350-700 BP').sort((a,b)=>a.properties.record_id.localeCompare(b.properties.record_id));
    assert.deepEqual(features,expected);
    const zero=features.filter(f=>f.properties.publication_value_posture==='invalid_zero_mass_replaced_with_null');
    assert.equal(zero.length,1); assert.equal(zero[0].properties.record_id,expectedId);
    assert.equal(zero[0].properties.quality_class,'low');
    for(const field of ['reconstruction_values','standard_errors']) assert.ok(Object.values(zero[0].properties[field]).every(v=>v===null));
    const usable=features.filter(f=>f.properties.quality_class!=='no_pollen_data' && f.properties.publication_value_posture!=='invalid_zero_mass_replaced_with_null');
    const panel=panels.find(row=>row.country===country && row.source_window==='350-700 BP' && row.metric_key==='OL');
    assert.ok(panel); assert.equal(features.length,Number(panel.cell_count)); assert.equal(usable.length,Number(panel.modeled_count)); assert.equal(Number(panel.invalid_zero_mass_count),1);
    assert.ok(Math.abs(Math.min(...usable.map(f=>f.properties.reconstruction_values.OL))-Number(panel.minimum_estimate_percent)) < 1e-9);
    receipt.scenarios.push({country,window:'350-700 BP',zero_mass_id:expectedId,source_quality:'low',features:features.length,modeled:usable.length,minimum_ol_percent:panel.minimum_estimate_percent,download_sha256:digest(bytes)});
  }
  assert.equal(receipt.runtime_errors.length,0); receipt.status='PASS';
} catch(error) {receipt.error=String(error.stack || error);process.exitCode=1;}
finally {if(cdp)cdp.close();if(runtime)await runtime.close();await new Promise(done=>server.close(done));receipt.served_files_sha256=Object.fromEntries([...served].sort());await writeFile(join(output,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');}
