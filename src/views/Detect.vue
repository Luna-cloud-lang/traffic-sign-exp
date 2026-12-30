<script setup>
import {ref,computed,onBeforeUnmount,onMounted,reactive} from 'vue'
import {UploadFilled} from '@element-plus/icons-vue'
import {ElMessage} from 'element-plus'
import {state as s,api,submit,refresh,media,percent} from '../state'

const {mode}=defineProps({mode:String})
const batch=mode==='batch', compare=mode==='compare'
const opt=reactive({conf:s.settings.conf,iou:s.settings.iou,imgsz:s.settings.imgsz,model:s.settings.model})
const files=ref([]), original=ref(''), results=ref([]), loading=ref(false)
const base=ref('yolov8n.pt'),epw=ref(s.models.files.some(x=>x.name==='gtsdb-epw-gpu.pt')?'gtsdb-epw-gpu.pt':'yolov8-epw.pt')
const names=computed(()=>s.models.files.map(x=>x.name))
const ready=computed(()=>compare?names.value.includes(base.value)&&names.value.includes(epw.value):names.value.includes(opt.model))
const job=computed(()=>s.jobs[mode])
const running=computed(()=>job.value&&['queued','running','paused','stopping','saving'].includes(job.value.status))
const busy=computed(()=>running.value||loading.value)
const phases={queued:'排队中',running:'处理中',paused:'已暂停',stopping:'正在停止',stopped:'已停止',failed:'失败',done:'已完成',saving:'正在保存'}
const selected=ref(), drag=ref(false)
const countLabels=details=>Object.entries(details.reduce((a,d)=>{a[d.name]=(a[d.name]||0)+1;return a},{}))
let timer,closed=false
function choose(list){
  if(busy.value||!list?.length)return
  if(list.length>(batch?100:1)){ElMessage.warning(batch?'一次最多选择 100 张':'一次仅选择一个文件');return}
  files.value=[...list];results.value=[];s.jobs[mode]=null
  if(original.value)URL.revokeObjectURL(original.value)
  original.value=URL.createObjectURL(files.value[0])
}
function form(blobs,kind){
  const data=new FormData()
  for(const [k,v] of Object.entries(opt)) data.set(k,v)
  for(const f of blobs)data.append('file',f,f.name||'image.jpg')
  data.set('kind',kind);data.set('base',base.value);data.set('epw',epw.value)
  return data
}
async function start(){
  if(!files.value.length)return ElMessage.warning('请先选择文件')
  loading.value=true;results.value=[]
  try{
    const data=form(files.value,mode)
    if(batch){
      s.jobs[mode]=await submit('jobs',data)
      poll()
    }else{
      results.value=compare?await submit('compare',data):[await submit('detect',data)]
      await refresh()
    }
  }finally{loading.value=false}
}
async function poll(){
  clearTimeout(timer)
  if(closed||!job.value)return
  const id=job.value.id
  try{
    const info=await api('jobs/'+id)
    if(job.value?.id!==id)return
    s.jobs[mode]=info
    if(!running.value){await refresh();return}
  }catch{return}
  if(!closed)timer=setTimeout(poll,500)
}
async function control(action){
  s.jobs[mode]=await submit('jobs/'+job.value.id,{action});poll()
}
onMounted(()=>{if(batch&&job.value)poll()})
onBeforeUnmount(()=>{closed=true;clearTimeout(timer);if(original.value)URL.revokeObjectURL(original.value)})
</script>
<template>
  <div class="stack">
    <div v-if="!ready" class="notice"><span>{{compare?'请准备类别相同的原版和改进版权重。':'未找到所选模型的本地权重，训练并加载后即可检测。'}}</span><a href="#models">查看训练步骤 →</a></div>
    <div v-if="compare" class="notice">请核对两边的训练轮数和输入尺寸。随包原版只训练了 1 轮，同图结果仅用于演示，不能用来判断改进是否有效。</div>
    <div v-else-if="opt.model==='gtsdb-epw-gpu.pt'||s.models.files.some(x=>x.name===opt.model&&x.epochs&&x.epochs<=10)" class="notice">当前为短轮次实验权重，存在漏检和误检，仅用于学习演示。</div>
    <section class="parameters">
      <label v-if="!compare">检测模型<el-select v-model="opt.model" :disabled="busy">
        <el-option v-for="n in names" :key="n" :value="n"/></el-select></label>
      <template v-else>
        <label>原版 YOLOv8n<el-select v-model="base" :disabled="busy"><el-option v-for="n in names" :value="n" :key="n"/></el-select></label>
        <label>改进 YOLOv8-EPW<el-select v-model="epw" :disabled="busy"><el-option v-for="n in names" :value="n" :key="n"/></el-select></label>
      </template>
      <label>置信度　<b>{{opt.conf.toFixed(2)}}</b><el-slider v-model="opt.conf" :min=".01" :max="1" :step=".01" :disabled="busy"/></label>
      <label>IoU 阈值　<b>{{opt.iou.toFixed(2)}}</b><el-slider v-model="opt.iou" :min=".01" :max="1" :step=".01" :disabled="busy"/></label>
    </section>
    <section class="stack">
      <input hidden ref="selected" type="file" accept="image/png,image/jpeg,image/webp,image/bmp" :multiple="batch" @change="choose($event.target.files);$event.target.value=''">
      <div class="drop" :class="{drag}" tabindex="0" role="button"
        @click="!busy&&selected.click()" @keydown.enter="!busy&&selected.click()"
        @dragover.prevent="drag=true" @dragleave="drag=false" @drop.prevent="drag=false;choose($event.dataTransfer.files)">
        <el-icon><UploadFilled/></el-icon>
        <b>{{files.length?(batch?'已选择 '+files.length+' 张图片':files[0].name):'拖拽'+(batch?'多张图片':'图片')+'到这里，或点击选择'}}</b>
        <small>{{batch?'最多 100 张，单张 ≤ 25 MB，总计 ≤ 512 MB':'JPG、PNG、WebP、BMP · 最大 25 MB'}}</small>
      </div>
      <div class="controls">
        <el-button type="primary" :loading="loading" :disabled="!ready||!files.length||running" @click="start">{{compare?'同图对比':'开始检测'}}</el-button>
        <template v-if="running">
          <el-button v-if="job.status==='paused'" @click="control('resume')">继续</el-button>
          <el-button v-else @click="control('pause')" :disabled="['saving','stopping'].includes(job.status)">暂停</el-button>
          <el-button type="danger" plain @click="control('stop')" :disabled="job.status==='saving'">停止</el-button>
        </template>
        <span v-if="compare" class="muted">各预热一次，再分别计时。单图耗时仅供本次比较。</span>
        <template v-if="job">
          <span>{{phases[job.status]}}　{{job.done}} / {{job.total||'—'}} 张　{{job.targets}} 个目标</span>
          <a v-if="job.result" :href="media(job.result)+'?download=1'" download><el-button>下载 ZIP</el-button></a>
        </template>
      </div>
      <el-progress v-if="job" :percentage="Math.min(100,Math.round(job.done*100/(job.total||1)))" :indeterminate="!job.total&&running"/>
      <el-alert v-if="job?.error" type="error" :title="job.error"/>
    </section>
    <div class="pair" v-if="original||job||!compare">
      <section v-if="!compare">
        <h3>{{batch?'首张预览':'原图'}}</h3>
        <div class="preview">
          <img v-if="original" :src="original"><span v-else>等待上传</span>
        </div>
      </section>
      <section v-if="!results.length&&!compare">
        <h3>检测结果</h3>
        <div class="preview">
          <img v-if="job?.preview" :src="media(job.preview)+'?v='+job.done">
          <span v-else>完成检测后显示</span>
        </div>
      </section>
      <section v-for="r in results" :key="r.id" class="stack">
        <h3>{{r.model}}<a :href="media(r.result)+'?download=1'" download>下载图片</a></h3>
        <img class="preview" :src="media(r.result)">
        <b>{{r.total}} 个目标 · {{r.ms.toFixed(1)}} ms</b>
        <div class="controls"><el-tag v-for="[name,n] in countLabels(r.details)" :key="name">{{name}} × {{n}}</el-tag></div>
        <el-table :data="r.details" max-height="280" empty-text="未检测到目标">
          <el-table-column label="类别" prop="name"/>
          <el-table-column label="置信度"><template #default="{row}">{{percent(row.score)}}</template></el-table-column>
          <el-table-column label="坐标"><template #default="{row}">{{row.box.join(', ')}}</template></el-table-column>
        </el-table>
      </section>
    </div>
  </div>
</template>
