import React,{useEffect,useState} from 'react';
import {RefreshCw,Save,Clock3,Users,Building2,GitCompare,RotateCcw,AlertTriangle,FlaskConical,Sparkles,Plus,Pencil,Trash2,CheckCircle2} from 'lucide-react';
const API=import.meta.env.VITE_API_URL||'http://127.0.0.1:8000';

export default function AdvancedAdmin({teachers,rooms,slots,days,divisions,courses,onRefreshData}){
 const [versions,setVersions]=useState([]),[report,setReport]=useState(null),[availability,setAvailability]=useState([]);
 const [teacher,setTeacher]=useState(teachers?.[0]?.id||''),[day,setDay]=useState('Monday'),[slot,setSlot]=useState(slots?.[0]?.id||1);
 const [resource,setResource]=useState({id:'',name:'',type:'classroom',capacity:60}),[resources,setResources]=useState([]);
 const [first,setFirst]=useState(''),[second,setSecond]=useState(''),[comparison,setComparison]=useState(null);
 const [entry,setEntry]=useState(''),[field,setField]=useState('day'),[value,setValue]=useState('Monday'),[message,setMessage]=useState('');
 const [managedRooms,setManagedRooms]=useState([]);
 const [roomForm,setRoomForm]=useState({id:'',name:'',type:'theory',capacity:70,department:'CSE',facilities:'',active:true});
 const [editingRoomId,setEditingRoomId]=useState(null);
 const load=async()=>{try{const [v,r,a,x,rm]=await Promise.all(['/api/admin/versions','/api/admin/quality-report','/api/admin/faculty-availability','/api/admin/resources','/api/admin/rooms?include_inactive=true'].map(u=>fetch(API+u)));setVersions(await v.json());if(r.ok)setReport(await r.json());setAvailability(await a.json());setResources(await x.json());if(rm.ok)setManagedRooms(await rm.json())}catch(e){setMessage('Could not load advanced administration data.')}};
 useEffect(()=>{load()},[]);
 const call=async(url,method='GET',body)=>{const r=await fetch(API+url,{method,headers:{'Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});const j=await r.json();if(!r.ok){const msg=typeof j.detail==='string'?j.detail:(j.detail?.message||JSON.stringify(j.detail)||'Request failed');throw new Error(msg)}return j};
 const act=async(fn,success)=>{try{const x=await fn();setMessage(success);await load();if(onRefreshData)await onRefreshData();return x}catch(e){setMessage(e.message)}};
 const saveManagedRoom=()=>{
  if(!roomForm.name.trim()){setMessage('Enter a Classroom or Laboratory name.');return}
  const payload={id:roomForm.id.trim()||undefined,name:roomForm.name.trim(),type:roomForm.type,capacity:Number(roomForm.capacity||60),department:roomForm.department.trim(),facilities:roomForm.facilities.trim(),active:Boolean(roomForm.active)};
  if(editingRoomId){
   act(()=>call(`/api/admin/rooms/${encodeURIComponent(editingRoomId)}`,'PUT',payload),`Updated room "${payload.name}".`).then(()=>{setEditingRoomId(null);setRoomForm({id:'',name:'',type:'theory',capacity:70,department:'CSE',facilities:'',active:true})});
  }else{
   act(()=>call('/api/admin/rooms','POST',payload),`Added new ${payload.type}: "${payload.name}" (capacity ${payload.capacity}).`).then(()=>{setRoomForm({id:'',name:'',type:'theory',capacity:70,department:'CSE',facilities:'',active:true})});
  }
 };
 const toggleRoomStatus=r=>act(()=>call(`/api/admin/rooms/${encodeURIComponent(r.id)}/status`,'PATCH',{active:r.active===false}),`${r.name} marked ${r.active===false?'Active':'Inactive'}.`);
 const deleteManagedRoom=r=>act(()=>call(`/api/admin/rooms/${encodeURIComponent(r.id)}`,'DELETE'),`Removed room "${r.name}".`);
 const mark=()=>act(()=>call('/api/admin/faculty-availability','PUT',{teacher_id:teacher,day,slot_id:Number(slot),unavailable:true}),'Faculty unavailability saved.');
 const compare=()=>act(async()=>{const x=await call(`/api/admin/versions/compare/${first}/${second}`);setComparison(x);return x},'Version comparison ready.');
 const restore=id=>act(()=>call(`/api/admin/versions/${id}/restore`,'POST',{}),'Previous timetable version restored.');
 const saveResource=()=>act(()=>call('/api/admin/resources','POST',{...resource,capacity:Number(resource.capacity)}),'Shared resource saved.');
 const edit=()=>act(()=>call(`/api/admin/timetable/${encodeURIComponent(entry)}`,'PATCH',{[field]:field==='slot_id'?Number(value):value}),'Manual edit validated and saved.');
 const [validation,setValidation]=useState(null);
 const [globalAudit,setGlobalAudit]=useState(null);
 const validate=()=>act(async()=>{const x=await call('/api/admin/validate');setValidation(x);return x},'Latest timetable validation completed.');
 const runGlobalAudit=()=>act(async()=>{const x=await call('/api/admin/ai-clash-resolve','POST',{});setGlobalAudit(x);return x},'Global multi-semester clash audit completed.');
 const applyFix=(target_uid,patch)=>act(async()=>{const x=await call('/api/admin/clash-resolution/apply','POST',{target_uid,patch});setGlobalAudit(x.analysis);return x},'Approved correction applied and re-validated.');

 return <><div className="page-title"><span className="eyebrow">DEPARTMENT CONTROL CENTER</span><h1>Advanced timetable administration</h1><p>Persistent Classroom &amp; Laboratory management, intelligent batch lab assignment, version history, faculty availability, and global clash auditing.</p></div>
 {message&&<div className="notice-panel"><AlertTriangle size={18}/><div>{message}</div></div>}

 <section className="panel" style={{marginBottom:18}}>
  <div className="panel-head">
   <div><h3><Building2 size={17}/> Classroom &amp; Laboratory Management (Persistent DB)</h3><p>Add new classrooms or laboratories, edit capacity/facilities, activate or deactivate rooms, and delete unassigned rooms. Active rooms immediately appear in all scheduling dropdowns.</p></div>
   <span className="soft-tag">{managedRooms.filter(r=>r.active!==false).length} ACTIVE · {managedRooms.length} TOTAL</span>
  </div>
  <div className="form-grid four">
   <label className="field">Room / Lab Name / Number<input placeholder="e.g. Hall No. 25 or ML Lab" value={roomForm.name} onChange={e=>setRoomForm({...roomForm,name:e.target.value})}/></label>
   <label className="field">Room Type<select value={roomForm.type} onChange={e=>setRoomForm({...roomForm,type:e.target.value})}><option value="theory">Classroom / Lecture Hall</option><option value="lab">Laboratory</option><option value="seminar_hall">Seminar Hall</option></select></label>
   <label className="field">Student Capacity<input type="number" min="1" value={roomForm.capacity} onChange={e=>setRoomForm({...roomForm,capacity:e.target.value})}/></label>
   <label className="field">Department / Wing<input placeholder="e.g. CSE or Chemistry" value={roomForm.department} onChange={e=>setRoomForm({...roomForm,department:e.target.value})}/></label>
   <label className="field">Room ID (optional on add)<input placeholder="Auto-generated if empty" value={roomForm.id} disabled={Boolean(editingRoomId)} onChange={e=>setRoomForm({...roomForm,id:e.target.value})}/></label>
   <label className="field">Equipment / Facilities (optional)<input placeholder="e.g. Projector, 75 PCs, Lab Benches" value={roomForm.facilities} onChange={e=>setRoomForm({...roomForm,facilities:e.target.value})}/></label>
   <label className="field">Status<select value={roomForm.active?'active':'inactive'} onChange={e=>setRoomForm({...roomForm,active:e.target.value==='active'})}><option value="active">Active (Available for scheduling)</option><option value="inactive">Inactive (Blocked from new schedules)</option></select></label>
   <div className="field" style={{justifyContent:'flex-end'}}>
    <span>Action</span>
    <div style={{display:'flex',gap:8}}>
     <button className="btn-primary" type="button" onClick={saveManagedRoom} style={{flex:1}}>{editingRoomId?<><CheckCircle2 size={15}/> Update Room</>:<><Plus size={15}/> Add Room / Lab</>}</button>
     {editingRoomId&&<button className="btn-outline" type="button" onClick={()=>{setEditingRoomId(null);setRoomForm({id:'',name:'',type:'theory',capacity:70,department:'CSE',facilities:'',active:true})}}>Cancel</button>}
    </div>
   </div>
  </div>
  <div className="table-wrap mt-panel">
   <table>
    <thead><tr><th>Room Name &amp; ID</th><th>Type</th><th>Capacity</th><th>Department &amp; Facilities</th><th>Status</th><th>Actions</th></tr></thead>
    <tbody>
     {managedRooms.map(r=><tr key={r.id}>
      <td><b>{r.name}</b><small className="subline"><code>{r.id}</code></small></td>
      <td><span className="type-pill">{r.type==='lab'?'Laboratory':'Classroom'}</span></td>
      <td><b>{r.capacity}</b> students</td>
      <td>{r.department||'CSE'}<small className="subline">{Array.isArray(r.facilities)?(r.facilities.join(', ')||'Standard equipment'):(r.facilities||'Standard equipment')}</small></td>
      <td><span className={`status-pill ${r.active===false?'inactive':'active'}`}>{r.active===false?'Inactive':'Active'}</span></td>
      <td><div className="row-actions">
       <button className="icon-btn" title="Edit room" onClick={()=>{setEditingRoomId(r.id);setRoomForm({id:r.id,name:r.name,type:r.type==='classroom'?'theory':(r.type||'theory'),capacity:r.capacity,department:r.department||'CSE',facilities:Array.isArray(r.facilities)?r.facilities.join(', '):(r.facilities||''),active:r.active!==false})}}><Pencil size={15}/></button>
       <button className="btn-outline mini-btn" onClick={()=>toggleRoomStatus(r)}>{r.active===false?'Activate':'Deactivate'}</button>
       <button className="icon-btn danger" title="Delete unassigned room" onClick={()=>deleteManagedRoom(r)}><Trash2 size={15}/></button>
      </div></td>
     </tr>)}
    </tbody>
   </table>
  </div>
 </section>

 <LaboratoryAssignmentPanel teachers={teachers} rooms={rooms} slots={slots} days={days} divisions={divisions||[]} courses={courses||[]} onMessage={setMessage}/>
 <section className="panel"><div className="panel-head"><div><h3><GitCompare size={17}/> Timetable versions</h3><p>Every generated schedule is saved as a separate version.</p></div><button className="btn-outline" onClick={()=>act(()=>load(),'Refreshed.')}> <RefreshCw size={15}/> Refresh</button></div>
 <div className="table-wrap"><table><thead><tr><th>Version</th><th>Name</th><th>Created</th><th>Action</th></tr></thead><tbody>{versions.map(v=><tr key={v.id}><td>#{v.id}</td><td>{v.name}</td><td>{v.created_at}</td><td><button className="btn-outline" onClick={()=>restore(v.id)}>Restore</button></td></tr>)}</tbody></table></div>
 <div className="form-grid"><label className="field">Compare version A<select value={first} onChange={e=>setFirst(e.target.value)}>{versions.map(v=><option value={v.id} key={v.id}>#{v.id} · {v.name}</option>)}</select></label><label className="field">Compare version B<select value={second} onChange={e=>setSecond(e.target.value)}>{versions.map(v=><option value={v.id} key={v.id}>#{v.id} · {v.name}</option>)}</select></label><button className="btn-primary" onClick={compare} disabled={!first||!second||first===second}>Compare versions</button></div>
 {comparison&&<pre className="validation-box">{JSON.stringify(comparison,null,2)}</pre>}</section>

 <section className="panel"><div className="panel-head"><div><h3><Users size={17}/> Faculty availability</h3><p>Mark unavailable day-period combinations; new timetable validation checks these records.</p></div></div><div className="form-grid"><label className="field">Faculty<select value={teacher} onChange={e=>setTeacher(e.target.value)}>{teachers.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label><label className="field">Day<select value={day} onChange={e=>setDay(e.target.value)}>{(days||['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday']).map(d=><option key={d}>{d}</option>)}</select></label><label className="field">Period<select value={slot} onChange={e=>setSlot(e.target.value)}>{slots.filter(s=>!s.is_break).map(s=><option key={s.id} value={s.id}>Period {s.id} · {s.start_time}</option>)}</select></label><button className="btn-primary" onClick={mark}>Save unavailability</button></div><div className="resource-row"><b>Recorded unavailable periods</b><span>{availability.length}</span></div>{availability.map((a,i)=><div className="resource-row" key={i}><span>{teachers.find(t=>t.id===a.teacher_id)?.name||a.teacher_id} · {a.day} · Period {a.slot_id}</span><button className="btn-outline" onClick={()=>act(()=>call('/api/admin/faculty-availability','PUT',{...a,unavailable:false}),'Availability restored.')}>Mark available</button></div>)}</section>

 <section className="panel"><div className="panel-head"><div><h3><Building2 size={17}/> Shared department resources</h3><p>Maintain resource records with type and capacity.</p></div></div><div className="form-grid"><label className="field">Resource ID<input value={resource.id} onChange={e=>setResource({...resource,id:e.target.value})}/></label><label className="field">Name<input value={resource.name} onChange={e=>setResource({...resource,name:e.target.value})}/></label><label className="field">Type<select value={resource.type} onChange={e=>setResource({...resource,type:e.target.value})}><option>classroom</option><option>lab</option><option>seminar_hall</option></select></label><label className="field">Capacity<input type="number" value={resource.capacity} onChange={e=>setResource({...resource,capacity:e.target.value})}/></label><button className="btn-primary" onClick={saveResource} disabled={!resource.id||!resource.name}>Add / update resource</button></div>{resources.map(r=><div className="resource-row" key={r.id}><span>{r.name||r.id} · {r.type} · capacity {r.capacity}</span><button className="btn-outline" onClick={()=>act(()=>call('/api/admin/resources/'+encodeURIComponent(r.id),'DELETE'),'Resource removed.')}>Remove</button></div>)}</section>

 <section className="panel"><div className="panel-head"><div><h3><Save size={17}/> Manual timetable editing</h3><p>Change one field, then immediately review hard-constraint validation warnings.</p></div></div><div className="form-grid"><label className="field">Scheduled entry ID<input value={entry} onChange={e=>setEntry(e.target.value)} placeholder="Copy entry_id from timetable API"/></label><label className="field">Field<select value={field} onChange={e=>{setField(e.target.value);setValue(e.target.value==='slot_id'?'1':'Monday')}}><option value="day">Day</option><option value="slot_id">Period ID</option><option value="primary_teacher_id">Faculty ID</option><option value="room_id">Room ID</option></select></label><label className="field">New value<input value={value} onChange={e=>setValue(e.target.value)}/></label><button className="btn-primary" onClick={edit} disabled={!entry||!value}>Apply change</button></div><div className="button-row"><button className="btn-outline" onClick={validate}>Run clash detection</button><button className="btn-outline" onClick={()=>act(()=>call('/api/admin/timetable/revert','POST',{}),'Last manual edit reverted.')}><RotateCcw size={15}/> Revert last edit</button></div>{validation&&<pre className="validation-box">{JSON.stringify(validation,null,2)}</pre>}</section>

 <section className="panel"><div className="panel-head"><div><h3><AlertTriangle size={17}/> Global multi-semester clash audit &amp; AI resolver</h3><p>Audit all saved weekly assignments, elective groups, and batch-wise labs together across all semesters.</p></div><button className="btn-primary" onClick={runGlobalAudit}>Run global clash audit</button></div>
 {globalAudit&&<div>
   <div className="resource-row"><b>Status</b><span>{globalAudit.valid?'CLEAN (0 clashes)':`${globalAudit.hard_clash_count} unresolved hard clash(es)`}</span></div>
   {(globalAudit.clashes||[]).map(c=><div className="ai-clash-card" key={c.id}>
     <div className="ai-clash-head"><b>{c.title}</b><span className="clash-badge">{c.clash_type}</span></div>
     <p>{c.description}</p>
     {(c.proposals||[]).length>0&&<div className="ai-proposals">
       <small><b>AI-verified suggestions (click to approve &amp; apply):</b></small>
       {c.proposals.map(p=><div className="ai-proposal-row" key={p.proposal_id}>
         <div><b>{p.title}</b><small className="subline">{p.reason} · Clashes: {p.clashes_before} → {p.clashes_after}</small></div>
         <button className="btn-outline" onClick={()=>applyFix(p.target_uid,p.patch)}>Approve &amp; Apply</button>
       </div>)}
     </div>}
   </div>)}
 </div>}</section>

 <section className="panel"><div className="panel-head"><div><h3><Clock3 size={17}/> Generation quality report</h3><p>Latest schedule coverage and faculty workload distribution.</p></div></div>{report?<pre className="validation-box">{JSON.stringify(report,null,2)}</pre>:<p>Generate a timetable to view its report.</p>}</section></>;
}


function LaboratoryAssignmentPanel({teachers,rooms,slots,days,divisions,courses,onMessage}){
 const API=import.meta.env.VITE_API_URL||'http://127.0.0.1:8000';
 const [semester,setSemester]=useState(String(divisions?.[0]?.semester||1));
 const [divisionId,setDivisionId]=useState(divisions?.[0]?.id||'');
 const [batch,setBatch]=useState('');
 const [courseId,setCourseId]=useState('');
 const [roomId,setRoomId]=useState('');
 const [day,setDay]=useState('Monday');
 const [durationHours,setDurationHours]=useState('2');
 const [startSlot,setStartSlot]=useState('1');
 const [customStartTime,setCustomStartTime]=useState('');
 const [customEndTime,setCustomEndTime]=useState('');
 const [instructor,setInstructor]=useState('');
 const [additional1,setAdditional1]=useState('');
 const [additional2,setAdditional2]=useState('');
 const [aiRecData,setAiRecData]=useState(null);
 const [teamCheck,setTeamCheck]=useState(null);
 const [assignments,setAssignments]=useState([]),[saving,setSaving]=useState(false);
 const div=divisions.find(x=>x.id===divisionId);
 const labs=courses.filter(c=>c.division_id===divisionId&&c.type==='lab');
 const course=labs.find(c=>c.id===courseId);
 const activeLabRooms=rooms.filter(r=>r.type==='lab'&&r.active!==false);
 const isChemCourse=Boolean(course&&((course.code||'').toUpperCase().includes('CHEM')||(course.name||'').toUpperCase().includes('CHEMISTRY')));
 const eligiblePrimaryTeachers=isChemCourse?teachers.filter(t=>String(t.department||'').toLowerCase()==='chemistry'):teachers;

 // Valid slots for the selected day (Saturday: morning <= 12:30 PM only, no slot >= 6)
 const validSlots=slots.filter(x=>!x.is_break&&(day!=='Saturday'||(x.is_saturday_valid&&x.id<6)));
 // 2-hour or 3-hour lab options
 const pairOptions=durationHours==='3'
   ?(day==='Saturday'
     ?[{id:'1',label:'08:00 AM – 11:00 AM',st:'08:00 AM',et:'11:00 AM'},{id:'2',label:'09:00 AM – 12:00 PM',st:'09:00 AM',et:'12:00 PM'}]
     :[{id:'1',label:'08:00 AM – 11:00 AM',st:'08:00 AM',et:'11:00 AM'},{id:'2',label:'09:00 AM – 12:00 PM',st:'09:00 AM',et:'12:00 PM'},{id:'4',label:'10:30 AM – 01:30 PM',st:'10:30 AM',et:'01:30 PM'}])
   :(day==='Saturday'?[[1,2],[4,5]]:[[1,2],[4,5],[8,9]])
     .filter(([a,b])=>validSlots.some(x=>x.id===a)&&validSlots.some(x=>x.id===b))
     .map(([a,b])=>{
       const x=slots.find(s=>s.id===a),y=slots.find(s=>s.id===b);
       return {id:String(a),label:`${x?.start_time} – ${y?.end_time}`,st:'',et:''};
     });

 useEffect(()=>{
   const firstOpt=pairOptions[0];
   if(!pairOptions.some(x=>x.id===String(startSlot))){
     setStartSlot(firstOpt?.id||'1');
     setCustomStartTime(firstOpt?.st||'');
     setCustomEndTime(firstOpt?.et||'');
   }else{
     const curOpt=pairOptions.find(x=>x.id===String(startSlot));
     setCustomStartTime(curOpt?.st||'');
     setCustomEndTime(curOpt?.et||'');
   }
 },[day,durationHours,startSlot]);

 const loadAssignments=async()=>{try{const r=await fetch(API+'/api/admin/laboratory-assignments');if(r.ok)setAssignments(await r.json())}catch{}}
 useEffect(()=>{const d=divisions.find(x=>String(x.semester)===semester);if(d){setDivisionId(d.id);setBatch('ALL')}},[semester,divisions]);
 useEffect(()=>{if(div){setBatch('ALL');const first=courses.find(c=>c.division_id===div.id&&c.type==='lab');setCourseId(first?.id||'')}},[divisionId]);
 useEffect(()=>{if(course){setInstructor(course.primary_teacher_id||'');setAdditional1('');setAdditional2('');if(course.batch_mode==='full')setBatch('ALL');else if(div?.batches?.length)setBatch(div.batches[0]);const preferred=activeLabRooms.find(r=>(course.code||'').toUpperCase().includes('CHEM')&&r.id==='LAB_CHEM')||activeLabRooms.find(r=>(course.code||'').toUpperCase().includes('MAT')&&r.id==='LAB_MATH')||activeLabRooms.find(r=>r.name.toLowerCase().includes((course.name||'').split(' ')[0].toLowerCase()))||activeLabRooms[0];setRoomId(preferred?.id||'')}},[courseId,divisionId]);
 useEffect(()=>{loadAssignments()},[]);

 useEffect(()=>{
  if(!courseId||!divisionId||!day||!startSlot){setAiRecData(null);setTeamCheck(null);return}
  let live=true;
  const qsRec=new URLSearchParams({course_id:courseId,division_id:divisionId,day,slot_id:startSlot,duration_hours:durationHours,primary_teacher_id:instructor||'',...(customStartTime&&customEndTime?{start_time:customStartTime,end_time:customEndTime}:{})});
  fetch(API+'/api/admin/laboratory-faculty-recommendations?'+qsRec)
    .then(r=>r.ok?r.json():null)
    .then(j=>{if(live)setAiRecData(j)})
    .catch(()=>{});
  const qsTeam=new URLSearchParams({course_id:courseId,division_id:divisionId,day,slot_id:startSlot,primary_teacher_id:instructor||'',additional_teacher_1_id:additional1||'',additional_teacher_2_id:additional2||''});
  fetch(API+'/api/admin/laboratory-faculty-team?'+qsTeam).then(r=>r.ok?r.json():null).then(j=>{if(live)setTeamCheck(j)}).catch(()=>{});
  return()=>{live=false};
 },[courseId,divisionId,day,startSlot,durationHours,customStartTime,customEndTime,instructor,additional1,additional2,assignments]);

 const recP1=aiRecData?.recommended_priority_1;
 const recP2=aiRecData?.recommended_priority_2;
 const availOptions=(aiRecData?.all_eligible_available||[]);
 const unavailOptions=(aiRecData?.unavailable_or_ineligible||[]);

 const applyAiRecommendations=()=>{
   if(!recP1||!recP2) return;
   setAdditional1(recP1.teacher_id);
   setAdditional2(recP2.teacher_id);
   onMessage(`Selected AI Priority 1 (${recP1.faculty}) & Priority 2 (${recP2.faculty}).`);
 };

 const save=async()=>{
   if(!course||!batch||!roomId||!instructor||!additional1||!additional2){
     onMessage('Select the batch (or ALL), laboratory room, Course Instructor, Additional Faculty 1, and Additional Faculty 2.');return;
   }
   if(new Set([instructor,additional1,additional2]).size!==3){
     onMessage('Course Instructor, Additional Faculty 1 and Additional Faculty 2 must all be different people.');return;
   }
   setSaving(true);
   try{
     const r=await fetch(API+'/api/admin/laboratory-assignments',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({division_id:divisionId,batch_name:batch,course_id:courseId,room_id:roomId,day,slot_id:Number(startSlot),duration_hours:Number(durationHours),...(customStartTime&&customEndTime?{start_time:customStartTime,end_time:customEndTime}:{}),primary_teacher_id:instructor,additional_teacher_1_id:additional1,additional_teacher_2_id:additional2})});
     const j=await r.json();
     if(!r.ok){
       const msg=typeof j.detail==='string'?j.detail:(j.detail?.message||j.detail?.clashes?.[0]?.description||'Could not save laboratory assignment');
       throw new Error(msg);
     }
     const bLbl=batch==='ALL'?'ALL (Entire Division)':`Batch ${batch}`;
     onMessage(`Saved ${course.code} for ${bLbl}: ${j.assignment.time}. Faculty workloads and room availability updated.`);
     await loadAssignments();setAdditional1('');setAdditional2('');
   }catch(e){onMessage(e.message)}finally{setSaving(false)}
 };

 const remove=async(id)=>{
   try{const r=await fetch(API+'/api/admin/laboratory-assignments/'+id,{method:'DELETE'});const j=await r.json();if(!r.ok)throw new Error(j.detail||'Delete failed');onMessage('Laboratory assignment removed and workload recalculated.');await loadAssignments()}catch(e){onMessage(e.message)}
 };

 return <section className="panel">
  <div className="panel-head"><div><h3><FlaskConical size={17}/> Batch-wise laboratory scheduling &amp; AI additional faculty recommender</h3><p>Recommends Priority 1 &amp; Priority 2 additional faculty using live SDMCET clash checking, subject eligibility, saved history, and balanced workload.</p></div>{recP1&&recP2&&<button type="button" className="btn-outline" onClick={applyAiRecommendations}><Sparkles size={15}/> Apply AI Priority 1 &amp; 2</button>}</div>
  <div className="form-grid">
   <label className="field">Semester<select value={semester} onChange={e=>setSemester(e.target.value)}>{[...new Set(divisions.map(x=>String(x.semester)))].sort((a,b)=>Number(a)-Number(b)).map(x=><option key={x} value={x}>Semester {x}</option>)}</select></label>
   <label className="field">Division<select value={divisionId} onChange={e=>setDivisionId(e.target.value)}>{divisions.filter(x=>String(x.semester)===semester).map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
   <label className="field">Student batch<select value={batch} onChange={e=>setBatch(e.target.value)}><option value="ALL">ALL (Entire Division)</option>{(div?.batches||[]).map(x=><option key={x} value={x}>Batch {x}</option>)}</select></label>
   <label className="field">Laboratory subject<select value={courseId} onChange={e=>setCourseId(e.target.value)}>{labs.map(x=><option key={x.id} value={x.id}>{x.code} · {x.name}</option>)}</select></label>
   <label className="field">Laboratory room<select value={roomId} onChange={e=>setRoomId(e.target.value)}>{activeLabRooms.map(x=><option key={x.id} value={x.id}>{x.name} (Cap: {x.capacity})</option>)}</select></label>
   <div className="field day-choice-field"><span>Choose a day</span><div className="day-choice-menu">{(days||[]).map(x=><button type="button" key={x} className={day===x?'active':''} onClick={()=>setDay(x)}>{x}</button>)}</div></div>
   <label className="field">Laboratory duration<select value={durationHours} onChange={e=>setDurationHours(e.target.value)}><option value="2">2 continuous hours (standard)</option><option value="3">3 continuous hours (extended block)</option></select></label>
   <label className="field">Select laboratory time<select value={startSlot} onChange={e=>{setStartSlot(e.target.value);const o=pairOptions.find(p=>p.id===e.target.value);setCustomStartTime(o?.st||'');setCustomEndTime(o?.et||'')}}>{pairOptions.map(x=><option key={x.id} value={x.id}>{x.label} · {durationHours} hrs</option>)}</select></label>

   {/* Course Instructor */}
   <label className="field">Main Course Instructor{isChemCourse?' (Chemistry Faculty)':''}<select value={instructor} onChange={e=>{setInstructor(e.target.value);if(e.target.value===additional1)setAdditional1('');if(e.target.value===additional2)setAdditional2('')}}>{eligiblePrimaryTeachers.map(t=><option key={t.id} value={t.id}>{t.name} ({t.department})</option>)}</select></label>

   {/* Additional Faculty 1 with AI Priority & Disabled Clash reasons */}
   <label className="field">Additional Faculty 1 (AI Ranked)
     <select value={additional1} onChange={e=>setAdditional1(e.target.value)}>
       <option value="">Select eligible &amp; clash-free faculty</option>
       {availOptions.filter(t=>t.teacher_id!==additional2).map(t=><option key={t.teacher_id} value={t.teacher_id}>{t.priority_label?`[${t.priority_label}] `:''}{t.faculty} ({t.department}) · {t.current_hours} hrs</option>)}
       {unavailOptions.length>0&&<optgroup label="Unavailable / Ineligible (Cannot assign)">{unavailOptions.map(t=><option key={t.teacher_id} value={t.teacher_id} disabled>{t.faculty} — {t.unavailable_reason}</option>)}</optgroup>}
     </select>
   </label>

   {/* Additional Faculty 2 with AI Priority & Disabled Clash reasons */}
   <label className="field">Additional Faculty 2 (AI Ranked)
     <select value={additional2} onChange={e=>setAdditional2(e.target.value)}>
       <option value="">Select eligible &amp; clash-free faculty</option>
       {availOptions.filter(t=>t.teacher_id!==additional1).map(t=><option key={t.teacher_id} value={t.teacher_id}>{t.priority_label?`[${t.priority_label}] `:''}{t.faculty} ({t.department}) · {t.current_hours} hrs</option>)}
       {unavailOptions.length>0&&<optgroup label="Unavailable / Ineligible (Cannot assign)">{unavailOptions.map(t=><option key={t.teacher_id} value={t.teacher_id} disabled>{t.faculty} — {t.unavailable_reason}</option>)}</optgroup>}
     </select>
   </label>
  </div>

  {isChemCourse&&<div className="form-note" style={{background:'#eef5f9',color:'#275470'}}><b>Chemistry Lab Policy Enforced:</b> Candidates for <code>{course?.code}</code> ({course?.name}) are strictly filtered to qualified Chemistry department faculty. CSE and unrelated department faculty are excluded.</div>}

  {aiRecData&&<div className="ai-rec-panel">
   <div className="ai-rec-header">
    <b><Sparkles size={15}/> AI Recommendation for Two Additional Lab Faculties ({day} · {pairOptions.find(p=>p.id===startSlot)?.label||''})</b>
    <span className="subline">{availOptions.length} eligible &amp; clash-free · {unavailOptions.length} unavailable/ineligible</span>
   </div>
   {(recP1||recP2)?<div className="ai-rec-grid">
    {[recP1,recP2].filter(Boolean).map((rec,idx)=><div key={rec.teacher_id} className={`ai-rec-card ${idx===0?'p1':'p2'}`}>
     <div className="ai-rec-top">
      <span className="ai-badge">{rec.priority_label}</span>
      <button type="button" className="btn-outline mini-btn" onClick={()=>idx===0?setAdditional1(rec.teacher_id):setAdditional2(rec.teacher_id)}>Assign as Addl {idx+1}</button>
     </div>
     <b>{rec.faculty} <small>({rec.department} · {rec.current_hours}/{rec.max_weekly_hours} hrs/wk)</small></b>
     <ul>{(rec.reasons||[]).map((rsn,ri)=><li key={ri}>{rsn}</li>)}</ul>
    </div>)}
   </div>:<div className="inline-clash-warn"><AlertTriangle size={16}/><div><b>{aiRecData.message}</b></div></div>}
   {unavailOptions.filter(u=>u.eligible).length>0&&<details className="ai-unavail-details">
    <summary>View {unavailOptions.filter(u=>u.eligible).length} unavailable eligible faculty and exact clash reasons</summary>
    <div className="ai-unavail-list">
     {unavailOptions.filter(u=>u.eligible).slice(0,12).map(u=><div key={u.teacher_id} className="ai-unavail-chip"><b>{u.faculty}</b><span>{u.unavailable_reason}</span></div>)}
    </div>
   </details>}
   {(aiRecData.history_status?.missing_historical_data||[]).map((note,ni)=><div key={ni} className="subline" style={{marginTop:6}}>{note}</div>)}
  </div>}

  {teamCheck&&!teamCheck.valid&&<div className="inline-clash-warn">
    <AlertTriangle size={16}/>
    <div>
      <b>{teamCheck.message}</b>
      {(teamCheck.alternative_slots||[]).length>0&&<div className="suggest-line">
        <span>Suggested available slots with 3 eligible faculty:</span>
        {teamCheck.alternative_slots.map((alt,i)=><button type="button" key={i} className="btn-outline mini-btn" onClick={()=>{setDay(alt.day);setStartSlot(String(alt.start_slot));if(alt.recommended_team?.length>=3){setInstructor(alt.recommended_team[0].teacher_id);setAdditional1(alt.recommended_team[1].teacher_id);setAdditional2(alt.recommended_team[2].teacher_id)}}}>{alt.day} · {alt.time_range}</button>)}
      </div>}
    </div>
  </div>}

  <div className="form-note">Supporting faculty (Additional Faculty 1 &amp; 2) are stored internally for laboratory supervision, workload calculation, and global clash prevention. Only the Main Course Instructor is shown on timetable sheets and PDFs.</div>
  <div className="button-row">
   <button className="btn-primary" onClick={save} disabled={saving||!course||!batch||!additional1||!additional2||(aiRecData&&!aiRecData.valid)}>{saving?'Saving…':'Save laboratory assignment'}</button>
   <span className="subline">{course?`${course.code} · Lab credits: 1 · Duration: ${durationHours} continuous hours`:'No lab subject is configured for this division.'}</span>
  </div>

  <div className="panel-head" style={{marginTop:22}}><div><h3>Saved batch laboratory assignments</h3><p>{assignments.length} manually saved assignment(s)</p></div><button className="btn-outline" onClick={loadAssignments}><RefreshCw size={15}/> Refresh</button></div>
  <div className="table-wrap"><table><thead><tr><th>Semester / Division / Batch</th><th>Laboratory</th><th>Day &amp; time</th><th>Room</th><th>Course Instructor</th><th>Internal Co-Faculty Config</th><th>Action</th></tr></thead>
  <tbody>{assignments.map(a=><tr key={a.id}><td>{a.division_name} · {a.batch_name==='ALL'?'ALL (Entire Division)':`Batch ${a.batch_name}`}</td><td>{a.course_code} · {a.course_name}</td><td>{a.day}<br/>{a.time}</td><td>{a.room_name}</td><td><b>{a.primary_teacher_name}</b></td><td><small className="subline">{(a.secondary_teacher_names||[]).join(' · ')}</small></td><td><button className="btn-outline" onClick={()=>remove(a.id)}>Remove</button></td></tr>)}{!assignments.length&&<tr><td colSpan="7">No manual laboratory assignments saved yet.</td></tr>}</tbody></table></div>
 </section>;
}
