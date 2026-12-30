import {reactive, computed} from 'vue'
import {ElMessage} from 'element-plus'

export const state = reactive({
  online:false, stats:null, models:{files:[],device:'—'}, settings:{name:'本地用户', theme:'light'},
  detail:null, jobs:{}
})
export const active = computed(()=>state.models.files.find(x=>x.name===state.settings.model))
export const kinds = {image:'图片',batch:'批量',compare:'对比'}
export const service = ['5173','4173'].includes(location.port) ? 'http://'+location.hostname+':5050' : ''
export const media = file => file ? service+'/api/media/'+encodeURIComponent(file) : ''
export const percent = n => (n*100).toFixed(1)+'%'
export async function api(url, options={}) {
  try {
    const res = await fetch(service+'/api/'+url, options)
    if(!res.headers.get('content-type')?.includes('json')) throw Error('服务不可用，请检查 Flask 是否启动')
    const data = await res.json()
    if(!res.ok) throw Error(data.error || '请求未完成')
    return data
  } catch(e) {
    ElMessage.error(e.message==='Failed to fetch'?'无法连接后端服务':e.message)
    throw e
  }
}
export const submit = (url,body,method='POST') => api(url,body instanceof FormData ?
  {method,body}:{method,body:JSON.stringify(body),headers:{'Content-Type':'application/json'}})
export async function refresh(){
  try {
    const [stats,models,settings] = await Promise.all(['stats','models','settings'].map(x=>api(x)))
    Object.assign(state,{stats,models,settings,online:true})
    document.documentElement.classList.toggle('dark',settings.theme==='dark')
  }catch{state.online=false}
}
export async function save(values){
  state.settings = await submit('settings',values,'PUT')
  document.documentElement.classList.toggle('dark',state.settings.theme==='dark')
  ElMessage.success('已保存到本机')
}
export async function detail(row){
  state.detail = await api('history/'+row.id)
}
