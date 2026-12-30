<script setup>
import {ref,computed,onMounted,onBeforeUnmount} from 'vue'
import Chart from '../Chart.vue'
import {state as s,refresh,save,submit,api} from '../state'
import {ElMessage} from 'element-plus'
const props=defineProps({mode:String})
const experiments=ref([])
let poll
const latest=computed(()=>experiments.value[0])
const series=i=>Object.fromEntries(Object.entries(latest.value?.curve||{}).map(([k,v])=>[k,v[i]]))
async function readRuns(){
  try{
    const rows=await api('experiments')
    // 训练结束、可信权重已复制到本地后，刷新下方列表并保留用户选择。
    if(rows[0]?.evaluated && (!latest.value?.evaluated || rows[0].run!==latest.value.run))await refresh()
    experiments.value=rows
  }catch{ /* 后端短暂断开时保留最近一次轮次，等待下次刷新 */ }
}
onMounted(()=>{if(props.mode==='models'){readRuns();poll=setInterval(readRuns,15000)}})
onBeforeUnmount(()=>clearInterval(poll))
const form=ref({...s.settings}),busy=ref('')
async function load(row,makeDefault){
  busy.value=row.name
  try{
    s.models=await submit('models/load',{name:row.name})
    if(makeDefault)await save({model:row.name})
    else ElMessage.success('权重已加载')
  }finally{busy.value=''}
}
</script>
<template>
  <div v-if="mode==='models'" class="stack">
    <section v-if="latest">
      <h3>最近训练 <small>GTSDB 验证集 · 每 15 秒刷新</small></h3>
      <div class="subrow">
        <b>{{latest.model==='BASE'?'YOLOv8n':'YOLOv8-'+latest.model}}　{{latest.device==='cpu'?'CPU':'GPU '+latest.device}}　{{latest.size}} px</b>
        <b>已记录 {{latest.done}} / {{latest.plan}} 轮{{latest.evaluated?' · 已复验':''}}</b>
      </div>
      <el-progress style="margin:12px 0 18px" color="#078574" :percentage="Math.min(100,Math.round(latest.done/latest.plan*100))" :show-text="false"/>
      <div class="pair" v-if="latest.curve">
        <div><div class="modelname">训练框损失 <b>{{latest.values[0].toFixed(4)}}</b></div><Chart type="line" decimal :data="series(0)"/></div>
        <div><div class="modelname">验证 mAP50 <b>{{(latest.values[3]*100).toFixed(2)}}%</b></div><Chart type="line" decimal :data="series(3)"/></div>
      </div>
      <p class="tip">横轴为已完成的轮次。上方显示最后一轮，最佳权重可能来自更早的轮次。关闭网页不会中断独立运行的训练进程。</p>
    </section>
    <section>
      <h3>本地模型 <el-button @click="refresh">重新扫描</el-button></h3>
      <p>当前默认文件　<b>{{s.settings.model}}</b></p>
      <el-table :data="s.models.files" empty-text="weights 目录中暂无 .pt 文件">
        <el-table-column prop="name" label="文件" min-width="168"/>
        <el-table-column prop="mb" label="MB" width="84"/>
        <el-table-column prop="epochs" label="计划轮数" width="90"/>
        <el-table-column label="结构 / 类别" width="140"><template #default="{row}">{{row.loaded?row.variant+' / '+row.classes+' 类':'待加载'}}</template></el-table-column>
        <el-table-column label="参数量 / 步长" min-width="155"><template #default="{row}">{{row.loaded?row.params.toLocaleString()+' / '+row.stride.join(','):'—'}}</template></el-table-column>
        <el-table-column label="操作" width="218" fixed="right"><template #default="{row}">
          <el-button @click="load(row,false)" :loading="busy===row.name">{{row.loaded?'重载':'加载'}}</el-button>
          <el-button type="primary" @click="load(row,true)" :disabled="!!busy">设为默认</el-button>
        </template></el-table-column>
      </el-table>
    </section>
    <section v-if="experiments.length">
      <h3>实验记录 <small>最近 12 次</small></h3>
      <el-table :data="experiments" size="small">
        <el-table-column label="模型" prop="model" width="82"/>
        <el-table-column label="轮次" width="82"><template #default="{row}">{{row.done}} / {{row.plan}}</template></el-table-column>
        <el-table-column label="设备" width="78"><template #default="{row}">{{row.device==='cpu'?'CPU':'GPU '+row.device}}</template></el-table-column>
        <el-table-column label="尺寸" prop="size" width="66"/>
        <el-table-column v-for="(key,i) in ['框损失','精确率','召回率','mAP50','mAP50-95']" :key="key" :label="key" min-width="98">
          <template #default="{row}">{{row.values[i].toFixed(4)}}</template>
        </el-table-column>
        <el-table-column label="实验目录" prop="run" min-width="130" show-overflow-tooltip/>
      </el-table>
      <p class="tip">这里显示每次实验最后写入的一轮。最佳权重可能来自更早的轮次。设备和尺寸以训练参数为准。</p>
    </section>
    <section class="guide">
      <h3>第一次使用</h3>
      <p>1　按 README.txt 下载并解压 GTSDB，进入项目根目录，激活虚拟环境。</p>
      <p>2　转换并检查标注，再启动训练。样本不足时请先检查数据目录。</p>
      <pre>python -m scripts.prepare
python -m scripts.check_labels
python train.py --variant epw</pre>
      <p>3　训练成功后在本页重新扫描，选择本次发布的 .pt 文件。基线使用 --variant base 单独训练。</p>
      <p class="tip">仅使用自己训练或确信可信的权重。文件从项目 weights 目录读取，网页不接收外部权重上传。</p>
    </section>
  </div>
  <div v-else class="stack">
    <div class="pair">
      <section><h3>检测默认值</h3>
        <el-form label-position="top">
          <el-form-item label="置信度"><el-slider v-model="form.conf" :step=".01" :min=".01" :max="1" show-input/></el-form-item>
          <el-form-item label="IoU 阈值"><el-slider v-model="form.iou" :step=".01" :min=".01" :max="1" show-input/></el-form-item>
          <el-form-item label="输入尺寸"><el-select v-model="form.imgsz"><el-option v-for="n in [320,416,512,640,800,960,1280]" :value="n" :key="n"/></el-select></el-form-item>
        </el-form>
        <a href="#models">选择默认模型 →</a>
      </section>
      <section><h3>个人信息与外观</h3>
        <el-form label-position="top">
          <el-form-item label="显示名称"><el-input v-model="form.name" maxlength="32"/></el-form-item>
          <el-form-item label="学校 / 单位"><el-input v-model="form.school" maxlength="64" placeholder="选填，仅保存在本机"/></el-form-item>
          <el-form-item label="主题"><el-radio-group v-model="form.theme"><el-radio-button value="light">浅色</el-radio-button><el-radio-button value="dark">深色</el-radio-button></el-radio-group></el-form-item>
        </el-form>
      </section>
    </div>
    <div><el-button type="primary" @click="save(form)">保存全部设置</el-button></div>
    <section><h3>关于智路识标 <small>v1.0</small></h3>
      <p>基于改进YOLOv8的交通标志检测系统</p>
      <p class="muted">YOLOv8-EPW · C2f_EMA 注意力 · P2 至 P5 四尺度检测 · WIoU v3</p>
      <p class="muted">用于本地教学与算法实验。结果可能漏检或误检，请勿用于实际驾驶决策。</p>
    </section>
  </div>
</template>
