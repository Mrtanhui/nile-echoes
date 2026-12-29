"""Instrument a disposable copy of the renderer. Keep runtime and A/B runs uninstrumented."""
import shutil
from pathlib import Path
root=Path(__file__).resolve().parents[1]
work=root/'Build/StageProfiling'
work.mkdir(exist_ok=True,parents=True)
for path in (root/'Bridge/Core').iterdir():
    if path.is_file():shutil.copyfile(path,work/path.name)
for name in ('StageSamples.hpp','NileBench.mm','MotionBench.inl'):shutil.copyfile(root/'Tools'/name,work/name)
def patch(name,pairs):
    path=work/name
    s=path.read_text()
    for src,dst in pairs:
        assert s.count(src)==1,(name,src,s.count(src))
        s=s.replace(src,dst,1)
    path.write_text(s)
def wrap(key,expr):
    return ('renderCommandEncoderWithDescriptor:'+expr+']','renderCommandEncoderWithDescriptor:stages.render('+key+','+expr+')]')
patch('Renderer.hpp',[
    ('class Renderer {\npublic:', '#include "StageSamples.hpp"\nclass Renderer {\npublic:\n    StageSamples stages;'),
    wrap('load?(i?"shadow-far":"shadow-near"):(i?"rebuild-far":"rebuild-near")','renderPass(nil,nil,target,1.f,load)'),
    wrap('"mirror"','target'),wrap('"main"','renderPass(scene,attr,depth)'),
    wrap('"polish"','renderPass(toned)'),wrap('"resolve"','renderPass(output,history[frameNum&1])'),
    ('auto blit=[cmd blitCommandEncoder];\n            [blit copyFromTexture:shadowBase[0]', 'auto blit=stages.copy("atlas",cmd);\n            [blit copyFromTexture:shadowBase[0]'),
    *[('e=[cmd computeCommandEncoder];[e setComputePipelineState:'+k+']','e=stages.compute("'+k+'",cmd);[e setComputePipelineState:'+k+']') for k in ['glow','exposure','environment']]])
patch('NileBench.mm',[('r.resize(w,h);','r.resize(w,h);r.stages.start(r.gpu.device,out);'),
    ('if(k>=n/3)', 'r.stages.capture(r.gpu.device,s.name,k,ms);if(k>=n/3)')])
patch('MotionBench.inl',[('check(gpuMs>0','renderer.stages.capture(renderer.gpu.device,titles[section],j,gpuMs);check(gpuMs>0')])
