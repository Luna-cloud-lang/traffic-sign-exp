<script setup>
import {ref,computed,onMounted} from 'vue'
import {ElMessageBox} from 'element-plus'
import {api,state as s,detail,kinds,refresh,service} from '../state'
const data=ref({rows:[],total:0}),page=ref(1),q=ref(''),dates=ref([]),cat=ref('')
const query=computed(()=>new URLSearchParams({q:q.value,category:cat.value||'',start:dates.value?.[0]||'',end:dates.value?.[1]||''}).toString())
async function search(n=1){page.value=n;data.value=await api('history?'+query.value+'&page='+n)}
async function erase(row){
  try{await ElMessageBox.confirm('同时删除本条记录的原图与检测文件，无法恢复。','确认删除',{type:'warning'})}catch{return}
  await api('history/'+row.id,{method:'DELETE'});await refresh();await search()
}
onMounted(()=>search())
</script>
<template>
  <section class="stack">
    <div class="controls">
      <el-input v-model="q" clearable placeholder="文件、模型或类别" @keyup.enter="search()"/>
      <el-select v-model="cat" clearable filterable placeholder="全部类别"><el-option v-for="(_,k) in s.stats.classes" :key="k" :value="k"/></el-select>
      <el-date-picker type="daterange" v-model="dates" value-format="YYYY-MM-DD" start-placeholder="开始日期" end-placeholder="结束日期"/>
      <el-button type="primary" @click="search()">查询</el-button>
      <a :href="service+'/api/history.xlsx?'+query" download><el-button>导出 Excel</el-button></a>
    </div>
    <el-table :data="data.rows" empty-text="未找到检测记录">
      <el-table-column prop="created" label="时间" width="170"/>
      <el-table-column prop="filename" label="文件" min-width="118" show-overflow-tooltip/>
      <el-table-column label="类型" width="82"><template #default="{row}">{{kinds[row.kind]}}</template></el-table-column>
      <el-table-column label="类别" min-width="120" show-overflow-tooltip><template #default="{row}">{{row.classes.join('、')||'—'}}</template></el-table-column>
      <el-table-column prop="total" label="目标" width="70"/>
      <el-table-column label="耗时 / 张" width="110"><template #default="{row}">{{row.ms.toFixed(1)}} ms</template></el-table-column>
      <el-table-column label="操作" fixed="right" width="120"><template #default="{row}">
        <el-button link type="primary" @click="detail(row)">详情</el-button><el-button link type="danger" @click="erase(row)">删除</el-button>
      </template></el-table-column>
    </el-table>
    <el-pagination background :current-page="page" layout="total,prev,pager,next" :total="data.total" :page-size="15" @current-change="search"/>
  </section>
</template>
