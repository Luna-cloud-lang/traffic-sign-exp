<script setup>
import {ref,onMounted,onBeforeUnmount,watch} from 'vue'
import * as echarts from 'echarts/core'
import {LineChart,BarChart,PieChart} from 'echarts/charts'
import {TooltipComponent,GridComponent,LegendComponent} from 'echarts/components'
import {SVGRenderer} from 'echarts/renderers'
import {state} from './state'
echarts.use([LineChart,BarChart,PieChart,TooltipComponent,GridComponent,LegendComponent,SVGRenderer])
const props=defineProps({type:String,data:Object,decimal:Boolean})
const node=ref()
let chart,observer
function draw(){
  const pie=props.type==='pie', line=props.type==='line'
  const color=state.settings.theme==='dark'?'#a2b6c5':'#68788b'
  const theme=['#078574','#468ddb','#e9a337','#906bdf','#ee7663','#4baebc']
  const values=Object.values(props.data)
  const labels=Object.keys(props.data)
  const tooltip={trigger:pie?'item':'axis',renderMode:'richText'}
  const config=pie?{
    legend:{type:'scroll',orient:'vertical',right:4,top:'middle',textStyle:{color},icon:'circle',itemHeight:9},
    series:[{type:'pie',center:['31%','50%'],radius:['50%','76%'],label:{show:false},
      data:labels.map((name,i)=>({name,value:values[i]}))}]
  }:{
    grid:{top:15,bottom:12,left:4,right:18,containLabel:true},
    xAxis:{type:'category',data:labels,axisLine:{show:false},axisTick:{show:false},
      axisLabel:{color,margin:14},boundaryGap:!line},
    yAxis:{type:'value',min:0,minInterval:props.decimal?0:1,max:Math.max(...values)===0?(props.decimal?1:4):undefined,
      axisLabel:{color},splitLine:{lineStyle:{color:'#8096a72e',type:'dashed'}}},
    series:[line?{type:'line',data:values,smooth:.25,symbol:'circle',symbolSize:7,
      lineStyle:{width:3},itemStyle:{borderColor:'#fff',borderWidth:1.5},areaStyle:{color:'#069b8225'}}
      :{type:'bar',barMaxWidth:38,data:values,itemStyle:{borderRadius:[5,5,0,0]}}]
  }
  chart.setOption({animation:false,color:theme,tooltip,...config},true)
}
onMounted(()=>{chart=echarts.init(node.value,null,{renderer:'svg'});draw()
  observer=new ResizeObserver(()=>chart.resize());observer.observe(node.value)})
watch(()=>[props.data,state.settings.theme],()=>{if(chart)draw()},{deep:true})
onBeforeUnmount(()=>{observer?.disconnect();chart?.dispose()})
</script>
<template><div class="chart" ref="node"></div></template>
