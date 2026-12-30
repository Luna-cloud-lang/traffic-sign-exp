<script setup>
import {computed,onMounted,ref} from 'vue'
import {api} from '../state'
const all=ref([]),group=ref('全部'),q=ref('')
onMounted(async()=>{all.value=await api('catalog')})
const rows=computed(()=>all.value.filter(x=>(group.value==='全部'||x.group===group.value)&&
  (x.name+x.code).includes(q.value.trim().toLowerCase())))
const glyph=['20','30','50','60','70','80','80','100','120','超','货','╋','◆','','STOP','','货','━','!','↰','↱','〽','⌒','滑','窄','工','灯','人','童','骑','❄','鹿','','→','←','↑','↑↗','↖↑','↘','↙','⟳','超','货']
</script>
<template>
  <div class="stack">
    <div class="controls"><el-input v-model="q" placeholder="输入中文名称或类别编号" clearable/>
      <el-radio-group v-model="group"><el-radio-button v-for="t in ['全部',...new Set(all.map(v=>v.group))]" :key="t" :value="t">{{t}}</el-radio-button></el-radio-group>
    </div>
    <span class="muted">GTSDB · {{rows.length}} 项　图形为类别记忆示意，非标准标牌原图。</span>
    <div class="atlas">
      <section v-for="r in rows" :key="r.id">
        <svg viewBox="0 0 80 80" width="78" aria-hidden="true">
          <path v-if="r.group==='警告'" d="M40 8 74 69H6Z" fill="white" stroke="#d83842" stroke-linejoin="round" stroke-width="7"/>
          <path v-else-if="r.id===13" d="M40 71 74 12H6Z" fill="white" stroke="#d83842" stroke-linejoin="round" stroke-width="7"/>
          <path v-else-if="r.id===14" d="M25 5H55L75 25V55L55 75H25L5 55V25Z" fill="#ce2936" stroke="#fff" stroke-width="3"/>
          <path v-else-if="r.id===12" d="M40 4 76 40 40 76 4 40Z" fill="#ffce46" stroke="white" stroke-width="6"/>
          <circle v-else cx="40" cy="40" r="32" :fill="r.group==='指示'?'#2169c7':r.id===17?'#d83842':'white'"
            :stroke="r.group==='禁令'?'#d83842':r.group==='指示'?'#2169c7':'#7e8a92'" stroke-width="7"/>
          <text v-if="r.id!==12" x="40" :y="r.group==='警告'?57:49" text-anchor="middle" font-weight="bold"
            :fill="r.group==='指示'||[14,17].includes(r.id)?'white':'#172432'" :font-size="r.id===14?17:r.group==='警告'?22:26">{{glyph[r.id]}}</text>
          <path v-if="r.group==='解除限制'" d="M15 60 60 15 M19 65 65 19 M24 69 69 24" stroke="#65707d" stroke-width="3"/>
        </svg>
        <strong>{{r.name}}</strong><small>{{r.code}} · {{r.group}}</small>
      </section>
    </div>
    <el-empty v-if="!rows.length" description="没有匹配的标志"/>
  </div>
</template>
