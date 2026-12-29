import {existsSync,statSync} from 'node:fs';import {fileURLToPath} from 'node:url';
export async function resolve(spec,context,next){
if(spec.startsWith('.')&&context.parentURL){
let url=new URL(spec,context.parentURL),p=fileURLToPath(url);
if(spec.endsWith('.json'))return next(spec,{...context,importAttributes:{type:'json'}});
if(!/\.[a-z]+$/i.test(p)){for(const ext of ['.js','/index.js'])if(existsSync(p+ext))return next(url.href+ext,context);}
}
return next(spec,context);
}
export async function load(url,context,next){if(url.endsWith('.json')){const {readFileSync}=await import('node:fs');return {format:'module',source:'export default '+readFileSync(fileURLToPath(url),'utf8'),shortCircuit:true};}return next(url,context);}
