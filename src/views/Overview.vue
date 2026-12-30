<script setup>
import {computed} from 'vue'
import {DataLine,Calendar,Aim,Timer,ArrowRight,Document,Warning} from '@element-plus/icons-vue'
import Chart from '../Chart.vue'
import {state as s,active,detail,kinds} from '../state'
defineProps({mode:String})
const x=computed(()=>s.stats)
const metrics=computed(()=>[
 ['累计检测',x.value.count,'次',DataLine,'teal'],['今日检测',x.value.today,'次',Calendar,'blue'],
 ['识别目标',x.value.total,'个',Aim,'orange'],['平均耗时',x.value.avg??'—','ms',Timer,'purple']
])
const trend=computed(()=>Object.fromEntries(Object.entries(x.value.trend).map(([d,n])=>[d.slice(5).replace('-','/'),n])))
const confidence=computed(()=>Object.fromEntries(x.value.confidence.map((n,i)=>[i*10+'–'+(i+1)*10+'%',n])))
</script>
<template>
  <div class="stack">
    <div class="metrics">
      <section v-for="[name,num,unit,icon,tone] in metrics" :key="name" class="metric">
        <div><span>{{name}}</span><strong>{{num}} <small>{{unit}}</small></strong></div>
        <el-icon :class="tone"><component :is="icon"/></el-icon>
      </section>
    </div>
    <div :class="mode==='home'?'widepair':'pair'">
      <section><h3>检测趋势 <small>近 7 天 · 次</small></h3><Chart type="line" :data="trend"/></section>
      <section><h3>类别分布 <small>累计目标</small></h3>
        <Chart v-if="x.total" type="pie" :data="x.classes"/>
        <div v-else class="empty chart"><div class="ring"></div>暂无类别数据</div>
      </section>
    </div>
    <template v-if="mode==='home'">
      <div class="widepair">
        <section>
          <h3>最近检测<a href="#history">全部记录 <el-icon><ArrowRight/></el-icon></a></h3>
          <el-table :data="x.recent" size="small" @row-click="detail" class="clickable">
            <el-table-column prop="filename" label="文件名称" show-overflow-tooltip/>
            <el-table-column label="类型" width="72"><template #default="{row}">{{kinds[row.kind]}}</template></el-table-column>
            <el-table-column prop="total" label="目标数" width="70"/>
            <el-table-column prop="created" label="检测时间" width="150"/>
            <template #empty><div class="empty compact"><el-icon><Document/></el-icon>暂无记录，完成检测后将在这里显示</div></template>
          </el-table>
        </section>
        <section class="status">
          <h3>模型状态<a href="#models">管理 <el-icon><ArrowRight/></el-icon></a></h3>
          <div class="modelname"><b>{{active?.name||'YOLOv8-EPW'}}</b>
            <el-tag :type="active?.loaded?'success':'warning'" size="small">{{active?.loaded?'就绪':active?'待加载':'缺少权重'}}</el-tag></div>
          <div class="subrow"><span>推理设备</span><b>{{s.models.device}}</b></div>
          <div class="subrow"><span>输入尺寸</span><b>{{s.settings.imgsz}} × {{s.settings.imgsz}}</b></div>
          <p v-if="!active" class="tip">请按 README.txt 准备数据并训练模型，再到模型管理加载本地权重。</p>
          <p v-else class="tip">默认置信度 {{s.settings.conf}}　IoU {{s.settings.iou}}</p>
        </section>
      </div>
    </template>
    <template v-else>
      <div class="pair">
        <section><h3>目标置信度 <small>个</small></h3><Chart type="bar" :data="confidence"/></section>
        <section><h3>检测用时 <small>毫秒 / 张</small></h3><Chart type="bar" :data="x.speed"/></section>
      </div>
      <p class="muted">单图和批量按图片计次。模型对比会给两个模型各记一次。平均耗时为各次单图检测耗时的算术平均值。</p>
    </template>
  </div>
</template>
