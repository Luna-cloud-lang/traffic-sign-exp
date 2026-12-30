<script setup>
import {ref,computed,onMounted,onBeforeUnmount} from 'vue'
import {Grid,Picture,Files,Clock,DataAnalysis,Cpu,Switch,Collection,Setting,
  Refresh,ArrowRight,Menu,UploadFilled} from '@element-plus/icons-vue'
import {state as s,active,refresh,media,percent,kinds} from './state'
import Overview from './views/Overview.vue'
import Detect from './views/Detect.vue'
import History from './views/History.vue'
import Manage from './views/Manage.vue'
import Atlas from './views/Atlas.vue'

const links = [
  ['home','工作台',Grid,Overview,'概览'],
  ['image','图片检测',Picture,Detect,'检测工具'],
  ['batch','批量检测',Files,Detect],['compare','模型对比',Switch,Detect],
  ['history','历史记录',Clock,History,'数据与模型'],['stats','统计分析',DataAnalysis,Overview],
  ['models','模型管理',Cpu,Manage],['atlas','标志图鉴',Collection,Atlas],
  ['settings','系统设置',Setting,Manage,'偏好']
]
const hash=ref(location.hash.slice(1)), open=ref(false)
const current=computed(()=>links.find(x=>x[0]===hash.value)||links[0])
function change(){hash.value=location.hash.slice(1); open.value=false; window.scrollTo(0,0); refresh()}
onMounted(()=>{window.addEventListener('hashchange',change); refresh()})
onBeforeUnmount(()=>window.removeEventListener('hashchange',change))
</script>

<template>
  <div class="shell">
    <div v-if="open" class="scrim" @click="open=false"></div>
    <aside :class="{open}">
      <a class="brand" href="#home">
        <svg viewBox="0 0 44 44" width="40" aria-hidden="true"><rect width="44" height="44" rx="12" fill="#007f6a"/>
          <path d="M8 33 17 11H27L36 33Z" fill="white"/><path d="M22 11V33" stroke="#007f6a" stroke-width="2.8" stroke-dasharray="5 4"/>
          <circle cx="32" cy="12" r="6" fill="#ffc864" stroke="#007f6a" stroke-width="2"/></svg>
        <b>智路识标</b>
      </a>
      <nav>
        <template v-for="link in links" :key="link[0]">
          <small v-if="link[4]">{{link[4]}}</small>
          <a :href="'#'+link[0]" @click="open=false" :class="{active:current===link}">
            <el-icon><component :is="link[2]"/></el-icon>{{link[1]}}
          </a>
        </template>
      </nav>
      <div class="sidefoot"><i :class="{green:s.online}"></i>{{s.online?'本地服务已连接':'等待本地服务'}}<span>v1.0</span></div>
    </aside>
    <div class="workspace">
      <header>
        <button class="mobile" aria-label="打开菜单" @click="open=!open"><el-icon><Menu/></el-icon></button>
        <span class="subtitle">基于改进YOLOv8的交通标志检测系统</span>
        <div class="grow"></div>
        <el-button text circle title="刷新" @click="refresh"><el-icon><Refresh/></el-icon></el-button>
        <a href="#models" class="modelbadge"><i :class="{green:active?.loaded}"></i>{{active?.loaded?'模型就绪':active?'等待加载':'未加载权重'}}</a>
        <a href="#settings" class="profile"><b>{{s.settings.name?.slice(0,1)||'本'}}</b>{{s.settings.name}}</a>
      </header>
      <main>
        <div class="title">
          <h1>{{current[1]}}</h1>
          <a v-if="current[0]==='home'" href="#image"><el-button type="primary" :icon="UploadFilled">图片检测</el-button></a>
          <span v-else class="muted">{{s.models.device}}</span>
        </div>
        <el-alert v-if="!s.online" type="warning" :closable="false" title="正在连接本地服务，请确认 Flask 已启动后刷新。"/>
        <component v-if="s.stats" :is="current[3]" :mode="current[0]" :key="current[0]"/>
      </main>
    </div>
    <el-dialog :model-value="!!s.detail" @close="s.detail=null" title="检测详情" width="min(720px,94vw)">
      <div v-if="s.detail" class="stack">
        <strong>{{s.detail.filename}}</strong>
        <span>{{s.detail.created}} · {{s.detail.model}} · {{s.detail.ms.toFixed(1)}} ms / 张 · {{s.detail.total}} 个目标</span>
        <span>置信度阈值 {{s.detail.conf}}　IoU {{s.detail.iou}}</span>
        <div class="pair"><img :src="media(s.detail.original)"><img :src="media(s.detail.result)"></div>
        <el-table :data="s.detail.details" max-height="240" empty-text="未检测到目标">
          <el-table-column prop="name" label="类别"/>
          <el-table-column label="置信度"><template #default="{row}">{{percent(row.score)}}</template></el-table-column>
          <el-table-column label="坐标"><template #default="{row}">{{row.box?.join(', ')}}</template></el-table-column>
        </el-table>
        <a :href="media(s.detail.result)+'?download=1'" download><el-button type="primary">下载结果</el-button></a>
      </div>
    </el-dialog>
  </div>
</template>
