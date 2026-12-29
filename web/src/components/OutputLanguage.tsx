export type Language = 'zh-CN' | 'en';

export default function OutputLanguage({label,value,onChange}:{
 label:string;value:Language;onChange:(value:Language)=>void;
}){
 return <label className="output-language">{label}
  <select value={value} onChange={e=>onChange(e.target.value==='en'?'en':'zh-CN')}>
   <option value="zh-CN" lang="zh-CN">简体中文</option>
   <option value="en" lang="en">English</option>
  </select>
 </label>;
}
