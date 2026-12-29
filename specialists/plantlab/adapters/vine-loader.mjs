
import {existsSync} from 'node:fs';
export async function resolve(specifier,context,next){
 if(context.parentURL?.includes('/VegetationGeneratorThreeJS-main/src/')){
  if(specifier==='./bvh' && !existsSync(new URL('../node_modules/three-mesh-bvh',context.parentURL))) {
   return {url:'data:text/javascript,export%20function%20firstHitOnly(r)%7Breturn%20r%7D',shortCircuit:true};
  }
  if(specifier.startsWith('./')&&!specifier.endsWith('.ts')&&!specifier.endsWith('.js'))
   return next(specifier+'.ts',context);
 }
 return next(specifier,context);
}
