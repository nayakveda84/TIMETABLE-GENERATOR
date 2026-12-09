import AdvancedAdmin from './AdvancedAdmin.jsx';
import React, {useEffect, useMemo, useState} from 'react';
import { GraduationCap, LayoutDashboard, Users, BookOpen, CalendarDays, FlaskConical, Settings2, Search, Plus, Trash2, RefreshCw, Download, ChevronDown, Menu, X, CheckCircle2, AlertCircle, Clock3, Building2, UserRound, BookMarked, Sparkles, ArrowRight, Save, Printer, Pencil, ShieldAlert, Wand2 } from 'lucide-react';

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';
const DAYS = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
const SEMS = [1,3,5,7];
const semLabel = n => ({1:'I',3:'III',5:'V',7:'VII'}[n] || n);
const CATEGORY_LABELS = {
  regular_theory: 'Regular Theory',
  theory: 'Regular Theory',
  lab: 'Laboratory',
  open_elective: 'Open Elective',
  department_elective: 'Department / Professional Elective',
  project: 'Project'
};
const courseCategory = c => c.subject_category || (c.type === 'lab' ? 'lab' : (c.elective_type === 'open' ? 'open_elective' : ((c.elective_group || c.elective_type === 'department') ? 'department_elective' : 'regular_theory')));
const defaultLabRoomId = c => {const v=((c.code||'')+' '+(c.name||'')).toUpperCase();if(v.includes('CHEM'))return 'LAB_CHEM';if(v.includes('MAT'))return 'LAB_MATH';if(v.includes('POP')||v.includes('PROGRAMMING IN C'))return 'LAB_POP';if(v.includes('DIGITAL'))return 'LAB_DIGITAL';if(v.includes('UNIX')||v.includes('SHELL'))return 'LAB_UNIX';if(v.includes('DBMS')||v.includes('DATABASE'))return 'LAB_DBMS';if(v.includes('PYTHON'))return 'LAB_PYTHON';if(v.includes('IOT'))return 'LAB_IOT';if(v.includes('CNS')||v.includes('CRYPTO')||v.includes('SECURITY'))return 'LAB_CRYPTO';return 'LAB_DS'};
const empty = {institution:'SDM College of Engineering & Technology, Dharwad',department:'Department of Computer Science & Engineering',config:{days:DAYS,slots:[]},rooms:[],teachers:[],divisions:[],courses:[]};

// Compute actual credits for a course: labs are always 1 credit, others use their configured value
const courseCredits = c => c.type === 'lab' ? 1 : (c.credits ?? 3);

function App(){
 const [data,setData]=useState(empty), [loaded,setLoaded]=useState(false), [health,setHealth]=useState('checking');
 const [page,setPage]=useState('overview'), [role,setRole]=useState('admin'), [mobile,setMobile]=useState(false);
 const [result,setResult]=useState(null), [busy,setBusy]=useState(false), [notice,setNotice]=useState('');
 const [studentSem,setStudentSem]=useState('1'), [studentDiv,setStudentDiv]=useState('SEM1_DIV_A');
 const [facultyId,setFacultyId]=useState(''), [facultyClasses,setFacultyClasses]=useState([]);
 const [activeSem,setActiveSem]=useState('1'), [courseSearch,setCourseSearch]=useState('');
 const [newFaculty,setNewFaculty]=useState({id:'',name:'',designation:'Assistant Professor',email:''});
 const [newCourse,setNewCourse]=useState({id:'',name:'',code:'',division_id:'SEM1_DIV_A',primary_teacher_id:'',type:'theory',subject_category:'regular_theory',lecture_hours:3,tutorial_hours:0,practical_hours:0,credits:3,consecutive_slots:1,elective_group:'',batch_mode:'full',target_batches:[],secondary_teacher_ids:[]});
 const [newElective,setNewElective]=useState({name:'',code:'',division_id:'SEM5_DIV_A',primary_teacher_id:''});
 const [electiveGroups,setElectiveGroups]=useState([]);
 const [editingGroupId,setEditingGroupId]=useState(null);
 const [groupForm,setGroupForm]=useState({
   group_name:'',elective_type:'open_elective',semester:'3',division_id:'SEM3_DIV_A',
   shared_divisions:['SEM3_DIV_A'],division_counts:{},course_id:'',subject_code:'',subject_name:'',
   student_group:'Group 1',student_allocations:[],custom_student_ids:'',
   teacher_id:'',room_id:'HALL_18',day:'Monday',start_slot:'1',credits:3
 });
 const [globalAnalysis,setGlobalAnalysis]=useState(null);
 const [labSuggestions,setLabSuggestions]=useState([]);
 const [labTeamStatus,setLabTeamStatus]=useState(null);
 const [dayLabRecs,setDayLabRecs]=useState(null);
 const [schemes,setSchemes]=useState(null);
 const [allocations,setAllocations]=useState({});
 const [validation,setValidation]=useState([]);
 const [selectedDivision,setSelectedDivision]=useState('SEM1_DIV_A');
 const [allocationDivision,setAllocationDivision]=useState('SEM1_DIV_A');
 const [search,setSearch]=useState('');
 const emptyDays=Object.fromEntries(DAYS.map(d=>[d,[]]));
 const emptyDayStatus=Object.fromEntries(DAYS.map(d=>[d,{saved:false,saved_at:null,count:0}]));
 const [activeDay,setActiveDay]=useState('Monday');
 const [dayAssignments,setDayAssignments]=useState(emptyDays);
 const [dayStatus,setDayStatus]=useState(emptyDayStatus);
 const [unsavedDays,setUnsavedDays]=useState({});
 const [editingId,setEditingId]=useState(null);
 const [dayForm,setDayForm]=useState({
   semester:'1',division_id:'SEM1_DIV_A',session_type:'theory',batch_name:'Full Class',
   course_id:'',subject_name:'',subject_code:'',primary_teacher_id:'',
   additional_teacher_1_id:'',additional_teacher_2_id:'',room_id:'',start_slot:'1',credits:3,
   elective_group_name:'',student_group:'Group 1',custom_student_ids:'',shared_divisions:['SEM1_DIV_A'],
   division_counts:{},combined_group_id:''
 });
 const [teacherWorkloads,setTeacherWorkloads]=useState([]);
 const [editingWorkloadId,setEditingWorkloadId]=useState(null);
 const [workloadForm,setWorkloadForm]=useState({max_weekly_hours:'16',max_daily_hours:'4',concession_hours:'0'});
 const [managedRooms,setManagedRooms]=useState([]);
 const [roomFilter,setRoomFilter]=useState('all');
 const [roomSearch,setRoomSearch]=useState('');
 const [editingRoomId,setEditingRoomId]=useState(null);
 const [roomForm,setRoomForm]=useState({id:'',name:'',type:'theory',capacity:'70',department:'CSE',building:'CSE Block',facilities:'',active:true});

 const refreshGlobalState=async()=>{
   try{
     const [da,eg,ga,wl,rm]=await Promise.all([
       fetch(API+'/api/admin/day-assignments'),
       fetch(API+'/api/admin/elective-groups'),
       fetch(API+'/api/admin/global-clashes'),
       fetch(API+'/api/admin/teachers/workload'),
       fetch(API+'/api/admin/rooms?include_inactive=true')
     ]);
     if(da.ok){
       const daJson=await da.json();
       if(daJson.days) setDayAssignments({...emptyDays,...daJson.days});
       if(daJson.status) setDayStatus({...emptyDayStatus,...daJson.status});
     }
     if(eg.ok) setElectiveGroups(await eg.json());
     if(ga.ok) setGlobalAnalysis(await ga.json());
     if(wl.ok){
       const wlJson=await wl.json();
       if(Array.isArray(wlJson.workloads)) setTeacherWorkloads(wlJson.workloads);
     }
     if(rm.ok) setManagedRooms(await rm.json());
   }catch{}
 };

 const refreshSdData=async()=>{
   try{
     const r=await fetch(API+'/api/sdmcet/data');
     if(r.ok){
       const json=await r.json();
       setData(json);
     }
     await refreshGlobalState();
   }catch{}
 };

 useEffect(()=>{(async()=>{try{
   const [d,h,da,eg,ga,lt,sc,wl,rm]=await Promise.all([
     fetch(API+'/api/sdmcet/data'),
     fetch(API+'/api/health'),
     fetch(API+'/api/admin/day-assignments'),
     fetch(API+'/api/admin/elective-groups'),
     fetch(API+'/api/admin/global-clashes'),
     fetch(API+'/api/timetable/latest'),
     fetch(API+'/api/sdmcet/curriculum-schemes'),
     fetch(API+'/api/admin/teachers/workload'),
     fetch(API+'/api/admin/rooms?include_inactive=true')
   ]);
   if(!d.ok) throw new Error('Backend data endpoint returned '+d.status);
   const json=await d.json(); setData(json); setLoaded(true); setHealth(h.ok?'online':'offline');
   setFacultyId(json.teachers?.[0]?.id||''); setSelectedDivision(json.divisions?.[0]?.id||'SEM1_DIV_A'); setAllocationDivision(json.divisions?.[0]?.id||'SEM1_DIV_A');
   if(da.ok){
     const daJson=await da.json();
     if(daJson.days) setDayAssignments({...emptyDays,...daJson.days});
     if(daJson.status) setDayStatus({...emptyDayStatus,...daJson.status});
   }
   if(eg.ok) setElectiveGroups(await eg.json());
   if(ga.ok) setGlobalAnalysis(await ga.json());
   if(sc.ok) setSchemes(await sc.json());
   if(wl.ok){
     const wlJson=await wl.json();
     if(Array.isArray(wlJson.workloads)) setTeacherWorkloads(wlJson.workloads);
   }
   if(rm.ok) setManagedRooms(await rm.json());
   else if(Array.isArray(json.rooms)) setManagedRooms(json.rooms);
   if(lt.ok){
     const latest=await lt.json();
     if(latest&&latest.schedule) setResult(latest);
   }
   const firstDiv=json.divisions?.[0];
   setDayForm(f=>({...f,semester:String(firstDiv?.semester||1),division_id:firstDiv?.id||'SEM1_DIV_A',room_id:firstDiv?.default_room_id||json.rooms?.[0]?.id||'',primary_teacher_id:json.teachers?.[0]?.id||'',shared_divisions:firstDiv?[firstDiv.id]:[]}));
   const sem3Div=json.divisions?.find(v=>v.semester===3)||firstDiv;
   setGroupForm(g=>({...g,semester:String(sem3Div?.semester||3),division_id:sem3Div?.id||'',shared_divisions:sem3Div?[sem3Div.id]:[],room_id:sem3Div?.default_room_id||json.rooms?.[0]?.id||'',teacher_id:json.teachers?.[0]?.id||''}));
   const init={}; const baseLoads={}; (json.courses||[]).forEach(c=>{baseLoads[c.primary_teacher_id]=(baseLoads[c.primary_teacher_id]||0)+Math.max(1,c.lecture_hours||c.practical_hours||1)});
   (json.courses||[]).forEach(c=>{
     const eligible=(json.teachers||[]).filter(t=>t.id!==c.primary_teacher_id).sort((a,b)=>(baseLoads[a.id]||0)-(baseLoads[b.id]||0)||a.name.localeCompare(b.name));
     const old=(c.secondary_teacher_ids||[]).filter(id=>id!==c.primary_teacher_id);
     init[c.id]={
       teacher:c.primary_teacher_id,
       additional1:old[0]||eligible[0]?.id||'',
       additional2:old[1]||eligible.find(t=>t.id!==(old[0]||eligible[0]?.id))?.id||'',
       room:c.type==='lab'?defaultLabRoomId(c):(json.divisions.find(v=>v.id===c.division_id)?.default_room_id||''),
       slot:'',day:'',
       semester:String(json.divisions.find(v=>v.id===c.division_id)?.semester||1)
     };
   });
   setAllocations(init);
 }catch(e){setHealth('offline');setNotice('Could not connect to backend. Start FastAPI at '+API+' and refresh. '+e.message)}})()},[]);

 useEffect(()=>{
   if(!loaded) return;
   if(['allocation','electives','facultyManage','rooms'].includes(page)&&!Object.values(unsavedDays).some(Boolean)){
     refreshGlobalState();
   }else if(['generated','students','faculty'].includes(page)){
     fetch(API+'/api/timetable/latest').then(r=>r.ok?r.json():null).then(lt=>{if(lt&&lt.schedule)setResult(lt)}).catch(()=>{});
   }
 },[page,loaded]);

 const divisions=data.divisions||[], teachers=data.teachers||[], courses=data.courses||[], rooms=data.rooms||[], slots=data.config?.slots||[];
 const filteredCourses=useMemo(()=>courses.filter(c=>(c.name+' '+c.code).toLowerCase().includes(courseSearch.toLowerCase())),[courses,courseSearch]);
 const divisionName=id=>divisions.find(d=>d.id===id)?.name||id;
 const teacherName=id=>teachers.find(t=>t.id===id)?.name||'Unassigned';
 const slotsFor=day=>slots.filter(s=>!s.is_break && (day!=='Saturday'||(s.is_saturday_valid && s.id<6)));
 const setAlloc=(id,key,value)=>setAllocations(a=>({...a,[id]:{...(a[id]||{}),[key]:value}}));

 const facultyLoad=teacherId=>{
   const periods=(result?.schedule||[]).filter(x=>x.primary_teacher_id===teacherId||(x.secondary_teacher_ids||[]).includes(teacherId)).length;
   return periods||courses.reduce((n,c)=>n+
     ((allocations[c.id]?.teacher||c.primary_teacher_id)===teacherId?Math.max(1,c.lecture_hours||c.practical_hours||1):0)+
     ([allocations[c.id]?.additional1,allocations[c.id]?.additional2].includes(teacherId)?Math.max(1,c.practical_hours||2):0),0);
 };

 const suggestedFaculty=(course,exclude=[])=>teachers
   .filter(t=>t.id!==(allocations[course.id]?.teacher||course.primary_teacher_id)&&!exclude.includes(t.id))
   .sort((a,b)=>facultyLoad(a.id)-facultyLoad(b.id)||a.name.localeCompare(b.name));

 const persistCourses=async nextCourses=>{
   try{await fetch(API+'/api/admin/catalog/courses',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({courses:nextCourses})})}catch{}
 };
 const persistTeachers=async nextTeachers=>{
   try{
     const r=await fetch(API+'/api/admin/catalog/teachers',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({teachers:nextTeachers})});
     if(r.ok) await refreshGlobalState();
   }catch{}
 };
 const updateCourse=(id,patch)=>{
   setData(d=>{
     const next=d.courses.map(c=>c.id===id?{...c,...patch}:c);
     persistCourses(next);
     return {...d,courses:next};
   });
 };
 const updateTeacher=(id,patch)=>setData(d=>({...d,teachers:d.teachers.map(t=>t.id===id?{...t,...patch}:t)}));
 const flash=m=>{setNotice(m);setTimeout(()=>setNotice(''),5500)};

 const loadDivision=async id=>{setBusy(true);try{
   if(result?.division_view?.[id]){setPage('students');setBusy(false);return}
   const r=await fetch(API+'/api/timetable/view/division/'+id);
   const j=await r.json();if(!r.ok)throw new Error(j.detail||'Timetable unavailable');
   setResult(old=>({...old,division_view:{...(old?.division_view||{}),[id]:j}}));
 }catch(e){flash(e.message)}finally{setBusy(false)}};

 const loadFaculty=async id=>{setBusy(true);try{
   if(result?.faculty_view?.[id]){setFacultyClasses(result.faculty_view[id]);setBusy(false);return}
   const r=await fetch(API+'/api/timetable/view/faculty/'+id);
   const j=await r.json();if(!r.ok)throw new Error('Could not load faculty timetable');setFacultyClasses(j)
 }catch(e){flash(e.message)}finally{setBusy(false)}};

  const daySlotRange=(day,stype,startSlot)=>{
    const sid=Number(startSlot||0);
    if(stype==='lab'){
      const s1=slots.find(s=>s.id===sid);
      const s2=slots.find(s=>s.id===sid+1);
      return {start_time:s1?.start_time||'',end_time:s2?.end_time||'',slot_ids:[sid,sid+1]};
    }
    const s1=slots.find(s=>s.id===sid);
    return {start_time:s1?.start_time||'',end_time:s1?.end_time||'',slot_ids:[sid]};
  };

  // Live weekly faculty workload across ALL saved day-wise assignments AND elective groups
  const dayFacultyLoad=teacherId=>{
    let hrs=0;
    DAYS.forEach(d=>{
      (dayAssignments[d]||[]).forEach(item=>{
        const ids=[item.primary_teacher_id,item.additional_teacher_1_id,item.additional_teacher_2_id,...(item.secondary_teacher_ids||[])].filter(Boolean);
        if(new Set(ids).has(teacherId)) hrs+=(item.slot_ids?.length||(item.session_type==='lab'?Number(item.duration_hours||2):1));
      });
    });
    (electiveGroups||[]).forEach(eg=>{
      const tid=eg.teacher_id||eg.primary_teacher_id;
      if(tid===teacherId && eg.day && (eg.slot_ids?.length||eg.start_slot)) hrs+=(eg.slot_ids?.length||1);
    });
    return hrs;
  };

  const getTeacherWorkloadInfo=t=>{
    const wl=teacherWorkloads.find(w=>w.teacher_id===t.id);
    const localSavedHrs=dayFacultyLoad(t.id);
    const genHrs=(result?.schedule||[]).filter(x=>x.primary_teacher_id===t.id||(x.secondary_teacher_ids||[]).includes(t.id)).length;
    const assignedHours=wl?wl.assigned_hours:localSavedHrs;
    const assignedSessions=wl?wl.assigned_sessions:localSavedHrs;
    const maxWeekly=Number(wl?.max_weekly_hours??t.max_weekly_hours??16);
    const maxDaily=Number(wl?.max_daily_hours??t.max_daily_hours??4);
    const concession=Number(wl?.concession_hours??t.concession_hours??0);
    const generatedHours=wl?wl.generated_hours:genHrs;
    const displayHours=assignedHours>0?assignedHours:generatedHours;
    const remaining=Math.max(0,maxWeekly-displayHours);
    const overloaded=displayHours>maxWeekly;
    return {assignedHours,assignedSessions,generatedHours,displayHours,maxWeekly,maxDaily,concession,remaining,overloaded};
  };

  const startEditWorkload=t=>{
    setEditingWorkloadId(t.id);
    setWorkloadForm({
      max_weekly_hours:String(t.max_weekly_hours??16),
      max_daily_hours:String(t.max_daily_hours??4),
      concession_hours:String(t.concession_hours??0)
    });
  };

  const saveTeacherWorkload=async teacherId=>{
    const rawW=String(workloadForm.max_weekly_hours??'').trim();
    const rawD=String(workloadForm.max_daily_hours??'').trim();
    const rawC=String(workloadForm.concession_hours??'0').trim();
    if(!/^\d+$/.test(rawW)||!/^\d+$/.test(rawD)||!/^\d+$/.test(rawC)){
      flash('Workload values must be valid non-negative whole numbers.');return;
    }
    const maxW=Number(rawW), maxD=Number(rawD), conc=Number(rawC);
    if(maxW<1||maxW>48){flash('Weekly workload limit must be between 1 and 48 hours.');return}
    if(maxD<1||maxD>12){flash('Daily workload limit must be between 1 and 12 hours.');return}
    if(maxD>maxW){flash('Daily workload limit cannot exceed weekly workload limit.');return}
    if(conc<0||conc>24){flash('Concession hours must be between 0 and 24.');return}
    setBusy(true);
    try{
      const r=await fetch(`${API}/api/admin/teachers/${encodeURIComponent(teacherId)}/workload`,{
        method:'PUT',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({max_weekly_hours:maxW,max_daily_hours:maxD,concession_hours:conc})
      });
      const j=await r.json();
      if(!r.ok) throw new Error(typeof j.detail==='string'?j.detail:(j.detail?.message||'Could not update workload'));
      if(Array.isArray(j.teachers)) setData(d=>({...d,teachers:j.teachers}));
      else setData(d=>({...d,teachers:d.teachers.map(x=>x.id===teacherId?{...x,max_weekly_hours:maxW,max_daily_hours:maxD,concession_hours:conc}:x)}));
      if(Array.isArray(j.workloads)) setTeacherWorkloads(j.workloads);
      if(j.validation) setGlobalAnalysis(j.validation);
      setEditingWorkloadId(null);
      flash(`Updated workload for ${j.teacher?.name||teacherId}: ${maxW} hrs/week (${maxD} hrs/day).`);
    }catch(e){flash(e.message)}finally{setBusy(false)}
  };

  const roomUsageList=roomId=>{
    const refs=[];
    DAYS.forEach(d=>{
      (dayAssignments[d]||[]).forEach(item=>{
        if(item.room_id===roomId) refs.push(`${d} · ${item.division_name||item.division_id} (${item.subject_code})`);
      });
    });
    (electiveGroups||[]).forEach(eg=>{
      if(eg.room_id===roomId) refs.push(`Elective ${eg.group_name} (${eg.subject_code})`);
    });
    (divisions||[]).forEach(div=>{
      if(div.default_room_id===roomId) refs.push(`Default room for ${div.name}`);
    });
    return [...new Set(refs)];
  };

  const saveManagedRoom=async()=>{
    const cleanName=roomForm.name.trim();
    if(!cleanName){flash('Enter a Classroom or Laboratory name / number.');return}
    const rawCap=String(roomForm.capacity??'').trim();
    if(!/^\d+$/.test(rawCap)||Number(rawCap)<1||Number(rawCap)>1000){
      flash('Room capacity must be a valid whole number between 1 and 1000.');return;
    }
    const cap=Number(rawCap);
    const dup=managedRooms.find(r=>r.id!==editingRoomId&&String(r.name||'').trim().toLowerCase()===cleanName.toLowerCase());
    if(dup){flash(`Duplicate room name: "${cleanName}" already exists (${dup.id}).`);return}
    const payload={
      id:roomForm.id.trim()||undefined,
      name:cleanName,
      type:roomForm.type,
      capacity:cap,
      department:roomForm.department.trim()||'CSE',
      building:roomForm.building.trim()||'CSE Block',
      facilities:roomForm.facilities.trim(),
      active:Boolean(roomForm.active)
    };
    setBusy(true);
    try{
      const url=editingRoomId?`${API}/api/admin/rooms/${encodeURIComponent(editingRoomId)}`:`${API}/api/admin/rooms`;
      const r=await fetch(url,{method:editingRoomId?'PUT':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
      const j=await r.json();
      if(!r.ok) throw new Error(typeof j.detail==='string'?j.detail:(j.detail?.message||'Could not save room'));
      if(Array.isArray(j.rooms)){
        setManagedRooms(j.rooms);
        setData(d=>({...d,rooms:j.rooms}));
      }
      await refreshSdData();
      setEditingRoomId(null);
      setRoomForm({id:'',name:'',type:'theory',capacity:'70',department:'CSE',building:'CSE Block',facilities:'',active:true});
      flash(editingRoomId?`Updated "${cleanName}" (capacity ${cap}).`:`Added ${payload.type==='lab'?'Laboratory':'Classroom'} "${cleanName}" (capacity ${cap}).`);
    }catch(e){flash(e.message)}finally{setBusy(false)}
  };

  const toggleManagedRoomStatus=async room=>{
    setBusy(true);
    try{
      const r=await fetch(`${API}/api/admin/rooms/${encodeURIComponent(room.id)}/status`,{
        method:'PATCH',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({active:room.active===false})
      });
      const j=await r.json();
      if(!r.ok) throw new Error(typeof j.detail==='string'?j.detail:(j.detail?.message||'Could not update status'));
      if(Array.isArray(j.rooms)){setManagedRooms(j.rooms);setData(d=>({...d,rooms:j.rooms}))}
      flash(`${room.name} marked ${room.active===false?'Active':'Inactive'}.`);
    }catch(e){flash(e.message)}finally{setBusy(false)}
  };

  const deleteManagedRoom=async room=>{
    const localRefs=roomUsageList(room.id);
    if(localRefs.length){
      flash(`Cannot delete "${room.name}": currently assigned (${localRefs.slice(0,2).join('; ')}). Reassign classes or deactivate instead.`);
      return;
    }
    setBusy(true);
    try{
      const r=await fetch(`${API}/api/admin/rooms/${encodeURIComponent(room.id)}`,{method:'DELETE'});
      const j=await r.json();
      if(!r.ok) throw new Error(typeof j.detail==='string'?j.detail:(j.detail?.message||'Could not delete room'));
      if(Array.isArray(j.rooms)){setManagedRooms(j.rooms);setData(d=>({...d,rooms:j.rooms}))}
      await refreshSdData();
      flash(`Deleted room "${room.name}".`);
    }catch(e){flash(e.message)}finally{setBusy(false)}
  };

  // Check if a faculty member has an overlapping class on a specific day & slot_ids across ALL semesters
  // Ignores matching same-semester, same-subject combined elective session when elecContext is active.
  const isTeacherBusyOn=(teacherId,day,slotIds,ignoreDayId=null,elecContext=null)=>{
    if(!teacherId) return null;
    const isSameElec=(recSem,recCat,recCode)=>{
      if(!elecContext?.isElec||!elecContext?.subjectCode) return false;
      const rIsElec=recCat==='open_elective'||recCat==='department_elective';
      return rIsElec&&Number(recSem)===Number(elecContext.semester)&&String(recCode||'').trim().toUpperCase()===String(elecContext.subjectCode||'').trim().toUpperCase();
    };
    for(const item of (dayAssignments[day]||[])){
      if(ignoreDayId && item.id===ignoreDayId) continue;
      const otherSlots=item.slot_ids||(item.session_type==='lab'?[Number(item.start_slot),Number(item.start_slot)+1]:[Number(item.start_slot)]);
      if(!slotIds.some(s=>otherSlots.includes(s))) continue;
      if(item.primary_teacher_id===teacherId&&isSameElec(item.semester,item.session_type,item.subject_code)) continue;
      const ids=[item.primary_teacher_id,item.additional_teacher_1_id,item.additional_teacher_2_id,...(item.secondary_teacher_ids||[])].filter(Boolean);
      if(ids.includes(teacherId)) return `${item.division_name||item.division_id} · ${item.subject_code}`;
    }
    for(const eg of (electiveGroups||[])){
      if(eg.day!==day) continue;
      const otherSlots=eg.slot_ids?.length?eg.slot_ids:(eg.start_slot?[Number(eg.start_slot)]:[]);
      if(!slotIds.some(s=>otherSlots.includes(s))) continue;
      const egTid=eg.teacher_id||eg.primary_teacher_id;
      if(egTid===teacherId&&isSameElec(eg.semester,eg.elective_type||'open_elective',eg.subject_code)) continue;
      if(egTid===teacherId) return `${eg.group_name} · ${eg.subject_code}`;
    }
    return null;
  };

  // Find existing matching elective row on the same day/slot/semester/subject/faculty to combine Div A + Div B
  const findCombinedElectiveMatch=(day,slotIds,semester,subjectCode,teacherId,ignoreDayId=null)=>{
    if(!subjectCode||!teacherId||!slotIds?.length) return null;
    const codeUp=String(subjectCode).trim().toUpperCase();
    return (dayAssignments[day]||[]).find(item=>{
      if(ignoreDayId&&item.id===ignoreDayId) return false;
      const rIsElec=item.session_type==='open_elective'||item.session_type==='department_elective';
      if(!rIsElec) return false;
      if(Number(item.semester)!==Number(semester)) return false;
      if(String(item.subject_code||'').trim().toUpperCase()!==codeUp) return false;
      if(item.primary_teacher_id!==teacherId) return false;
      const otherSlots=item.slot_ids||[Number(item.start_slot)];
      return slotIds.some(s=>otherSlots.includes(s));
    })||null;
  };

  // Fetch backend global available faculty suggestions, AI Priority 1/2 recommendations & 3-faculty team status dynamically
  useEffect(()=>{
    if(page!=='allocation'||dayForm.session_type!=='lab'||!activeDay||!dayForm.start_slot){setLabTeamStatus(null);setDayLabRecs(null);return}
    let live=true;
    const qs=new URLSearchParams({day:activeDay,start_slot:dayForm.start_slot,duration_hours:'2',prefer_cse:'true',ignore_uid:editingId?`DAY:${editingId}`:''});
    fetch(API+'/api/admin/global-faculty-suggestions?'+qs).then(r=>r.ok?r.json():[]).then(list=>{if(live)setLabSuggestions(list)}).catch(()=>{});
    const rqs=new URLSearchParams({
      day:activeDay,slot_id:dayForm.start_slot,duration_hours:'2',
      course_id:dayForm.course_id||'',division_id:dayForm.division_id||'',
      subject_code:dayForm.subject_code||'',subject_name:dayForm.subject_name||'',
      primary_teacher_id:dayForm.primary_teacher_id||'',ignore_uid:editingId?`DAY:${editingId}`:''
    });
    fetch(API+'/api/admin/laboratory-faculty-recommendations?'+rqs).then(r=>r.ok?r.json():null).then(j=>{if(live)setDayLabRecs(j)}).catch(()=>{});
    if(dayForm.course_id&&dayForm.division_id){
      const tqs=new URLSearchParams({course_id:dayForm.course_id,division_id:dayForm.division_id,day:activeDay,slot_id:dayForm.start_slot,primary_teacher_id:dayForm.primary_teacher_id||'',additional_teacher_1_id:dayForm.additional_teacher_1_id||'',additional_teacher_2_id:dayForm.additional_teacher_2_id||'',ignore_uid:editingId?`DAY:${editingId}`:''});
      fetch(API+'/api/admin/laboratory-faculty-team?'+tqs).then(r=>r.ok?r.json():null).then(j=>{if(live)setLabTeamStatus(j)}).catch(()=>{});
    }else{
      setLabTeamStatus(null);
    }
    return()=>{live=false};
  },[page,dayForm.session_type,dayForm.course_id,dayForm.division_id,dayForm.subject_code,dayForm.subject_name,dayForm.primary_teacher_id,dayForm.additional_teacher_1_id,dayForm.additional_teacher_2_id,activeDay,dayForm.start_slot,editingId,dayAssignments,electiveGroups]);

  const handleCoursePick=courseId=>{
    const c=courses.find(x=>x.id===courseId);
    if(!c){setDayForm(f=>({...f,course_id:''}));return}
    const cat=courseCategory(c);
    const isLab=cat==='lab'||c.type==='lab';
    const isElec=cat==='open_elective'||cat==='department_elective';
    const stype=isLab?'lab':(isElec?cat:'theory');
    const div=divisions.find(d=>d.id===c.division_id);
    const a=allocations[c.id]||{};
    const slotIds=isLab?[1,2]:[1];
    const pTid=a.teacher||c.primary_teacher_id||dayForm.primary_teacher_id;
    const isChem=isLab&&((c.code||'').toUpperCase().includes('CHEM')||(c.name||'').toUpperCase().includes('CHEMISTRY'));
    const eligCheck=t=>!isChem||String(t.department||'').toLowerCase()==='chemistry';
    const availCandidates=teachers
      .filter(t=>t.id!==pTid && eligCheck(t) && !isTeacherBusyOn(t.id,activeDay,slotIds,editingId))
      .sort((x,y)=>(x.department==='CSE'?0:1)-(y.department==='CSE'?0:1)||dayFacultyLoad(x.id)-dayFacultyLoad(y.id)||x.name.localeCompare(y.name));
    // Never silently accept default additional faculty if busy, ineligible, or duplicated
    const defA1=a.additional1||c.secondary_teacher_ids?.[0]||'';
    const defA2=a.additional2||c.secondary_teacher_ids?.[1]||'';
    const okA1=defA1&&teachers.find(t=>t.id===defA1&&eligCheck(t));
    const okA2=defA2&&teachers.find(t=>t.id===defA2&&eligCheck(t));
    const safeA1=(okA1 && defA1!==pTid && !isTeacherBusyOn(defA1,activeDay,slotIds,editingId))?defA1:(availCandidates[0]?.id||'');
    const safeA2=(okA2 && defA2!==pTid && defA2!==safeA1 && !isTeacherBusyOn(defA2,activeDay,slotIds,editingId))?defA2:(availCandidates.find(t=>t.id!==safeA1)?.id||'');
    const matchedEg=isElec
      ?(electiveGroups||[]).find(eg=>Number(eg.semester)===Number(div?.semester||dayForm.semester)&&String(eg.subject_code||'').trim().toUpperCase()===String(c.code||'').trim().toUpperCase())
      :null;
    const autoShared=matchedEg?.shared_divisions?.length?matchedEg.shared_divisions:[c.division_id];
    const autoCounts=matchedEg?.division_counts||{};
    setDayForm(f=>({
      ...f,
      course_id:c.id,
      semester:String(div?.semester||f.semester),
      division_id:matchedEg?.division_id||c.division_id,
      session_type:stype,
      batch_name:isLab?(c.batch_mode==='full'?'ALL':(div?.batches?.[0]||'A1')):(isElec?(matchedEg?.student_group||f.student_group||'Group 1'):'Full Class'),
      subject_name:matchedEg?.subject_name||c.name,
      subject_code:matchedEg?.subject_code||c.code,
      primary_teacher_id:matchedEg?.teacher_id||pTid,
      additional_teacher_1_id:isLab?safeA1:'',
      additional_teacher_2_id:isLab?safeA2:'',
      room_id:isLab?defaultLabRoomId(c):(matchedEg?.room_id||div?.default_room_id||f.room_id),
      start_slot:matchedEg?.start_slot?String(matchedEg.start_slot):(f.start_slot||'1'),
      credits:courseCredits(c),
      elective_group_name:isElec?(matchedEg?.group_name||''):f.elective_group_name,
      student_group:isElec?(matchedEg?.student_group||f.student_group||'Group 1'):f.student_group,
      custom_student_ids:matchedEg?(matchedEg.student_allocations||[]).join(', '):'',
      shared_divisions:autoShared,
      division_counts:autoCounts,
      combined_group_id:matchedEg?.combined_group_id||''
    }));
    if(matchedEg&&autoShared.length>1){
      flash(`Recognized combined Open Elective "${matchedEg.group_name}" (${autoShared.map(id=>`Div ${divisions.find(d=>d.id===id)?.section||id}`).join(' + ')}).`);
    }
  };

  const addOrUpdateDayItem=(allowConflicts=false)=>{
    const errs=[];
    const isLab=dayForm.session_type==='lab';
    const isElec=dayForm.session_type==='open_elective'||dayForm.session_type==='department_elective';
    const div=divisions.find(d=>d.id===dayForm.division_id);
    if(!div) errs.push('Select a valid Semester and Division.');
    if(!dayForm.subject_name.trim()||!dayForm.subject_code.trim()) errs.push('Enter Subject name and Subject code.');
    if(!dayForm.primary_teacher_id) errs.push('Select a Course Instructor.');
    if(!dayForm.room_id) errs.push('Select a Room / Laboratory.');
    if(!dayForm.start_slot) errs.push('Select a Start time.');
    if(isLab){
      const bUp=(dayForm.batch_name||'').trim().toUpperCase();
      if(!bUp||bUp==='FULL CLASS') errs.push('Select ALL (Entire Division) or a valid Batch for the laboratory session.');
      if(!dayForm.additional_teacher_1_id||!dayForm.additional_teacher_2_id) errs.push('Assign both Additional Faculty 1 and Additional Faculty 2 for laboratory sessions.');
      const facSet=new Set([dayForm.primary_teacher_id,dayForm.additional_teacher_1_id,dayForm.additional_teacher_2_id].filter(Boolean));
      if(facSet.size!==3) errs.push('Course Instructor, Additional Faculty 1, and Additional Faculty 2 must all be different.');
      if(activeDay==='Saturday'&&Number(dayForm.start_slot)>=6) errs.push('Saturday laboratory sessions must finish by 12:30 PM (8:00–10:00 AM or 10:30 AM–12:30 PM only).');
      const selRoom=rooms.find(r=>r.id===dayForm.room_id);
      if(bUp==='ALL'&&selRoom&&div&&selRoom.capacity>0&&selRoom.capacity<div.strength){
        errs.push(`Room Capacity Error: ${selRoom.name} capacity (${selRoom.capacity}) is insufficient for ALL of ${div.name} (${div.strength} students).`);
      }
      if(labTeamStatus&&!labTeamStatus.valid){
        errs.push(labTeamStatus.message||'Unable to assign laboratory: No three eligible faculty members are available for the complete selected time slot.');
      }
    }else if(isElec){
      if(!dayForm.student_group.trim()) errs.push('Enter a Student Group / Batch label for the elective.');
      if(activeDay==='Saturday'){
        const sl=slots.find(s=>s.id===Number(dayForm.start_slot));
        if(Number(dayForm.start_slot)>=6||(sl&&!sl.is_saturday_valid)) errs.push('Saturday classes must finish by 12:30 PM; 12:30 PM–01:30 PM and later slots are prohibited.');
      }
    }else if(activeDay==='Saturday'){
      const sl=slots.find(s=>s.id===Number(dayForm.start_slot));
      if(Number(dayForm.start_slot)>=6||(sl&&!sl.is_saturday_valid)) errs.push('Saturday classes must finish by 12:30 PM; 12:30 PM–01:30 PM and later slots are prohibited.');
    }

    const {start_time,end_time,slot_ids}=daySlotRange(activeDay,dayForm.session_type,dayForm.start_slot);
    const combineTarget=(isElec&&!editingId)
      ?findCombinedElectiveMatch(activeDay,slot_ids,dayForm.semester,dayForm.subject_code,dayForm.primary_teacher_id,null)
      :null;
    const mySharedRaw=isElec?[...new Set([dayForm.division_id,...(dayForm.shared_divisions||[])].filter(Boolean))]:[dayForm.division_id];
    const targetShared=combineTarget?[...new Set([...(combineTarget.shared_divisions||[combineTarget.division_id]),...mySharedRaw])]:mySharedRaw;
    const rawCounts=isElec?(dayForm.division_counts||{}):{};
    const cleanCounts={};
    targetShared.forEach(did=>{
      const val=Number((rawCounts[did]??combineTarget?.division_counts?.[did])||0);
      if(val>0) cleanCounts[did]=val;
    });
    const mergedCombCount=Object.values(cleanCounts).reduce((a,b)=>a+Number(b||0),0);
    const selRoom=rooms.find(r=>r.id===dayForm.room_id);
    if(isElec&&mergedCombCount>0&&selRoom&&selRoom.capacity>0&&selRoom.capacity<mergedCombCount){
      errs.push(`Room Capacity Error: ${selRoom.name} capacity (${selRoom.capacity}) is insufficient for combined student count (${mergedCombCount}).`);
    }

    // Structural errors cannot be bypassed even when staging conflicts for AI resolution
    if(errs.length){setValidation(errs);flash('Fix the structural form errors first.');return}

    const facIds=isLab?[dayForm.primary_teacher_id,dayForm.additional_teacher_1_id,dayForm.additional_teacher_2_id]:[dayForm.primary_teacher_id];
    const clashErrs=[];
    const effectiveIgnoreId=editingId||(combineTarget?combineTarget.id:null);
    const existingOther=(dayAssignments[activeDay]||[]).filter(x=>x.id!==effectiveIgnoreId);
    const elecSameDay=(electiveGroups||[]).filter(eg=>eg.day===activeDay);
    const myAllocs=(dayForm.custom_student_ids||'').split(',').map(s=>s.trim().toUpperCase()).filter(Boolean);
    const mergedAllocs=combineTarget?[...new Set([...(combineTarget.student_allocations||[]).map(s=>String(s).toUpperCase()),...myAllocs])]:myAllocs;
    const myTokens=myAllocs.length?myAllocs:(isElec?targetShared.map(d=>`${d}:${dayForm.student_group.trim()}`.toUpperCase()):[]);

    slot_ids.forEach(sid=>{
      existingOther.forEach(other=>{
        const otherSlots=other.slot_ids||(other.session_type==='lab'?[Number(other.start_slot),Number(other.start_slot)+1]:[Number(other.start_slot)]);
        if(!otherSlots.includes(sid)) return;
        const otherFac=[other.primary_teacher_id,other.additional_teacher_1_id,other.additional_teacher_2_id,...(other.secondary_teacher_ids||[])].filter(Boolean);
        const clashFac=facIds.find(fid=>otherFac.includes(fid));
        if(clashFac) clashErrs.push(`Global Faculty Clash on ${activeDay} (${start_time}–${end_time}): ${teacherName(clashFac)} is already assigned to ${other.division_name||other.division_id} · ${other.subject_code}.`);
        if(other.room_id===dayForm.room_id) clashErrs.push(`Room Clash on ${activeDay} (${start_time}–${end_time}): ${rooms.find(r=>r.id===dayForm.room_id)?.name||dayForm.room_id} is already booked for ${other.subject_code}.`);
        const otherIsElec=other.session_type==='open_elective'||other.session_type==='department_elective';
        if(isElec||otherIsElec){
          const otherShared=other.shared_divisions?.length?other.shared_divisions:[other.division_id];
          const commonDivs=targetShared.filter(d=>otherShared.includes(d));
          const otherAllocs=(other.student_allocations||[]).map(s=>s.toUpperCase());
          const otherTokens=otherAllocs.length?otherAllocs:(otherIsElec?otherShared.map(d=>`${d}:${other.student_group||other.batch_name||''}`.toUpperCase()):[`${other.division_id}:${other.batch_name}`.toUpperCase()]);
          const overlapToks=myTokens.filter(t=>otherTokens.includes(t));
          if((!isElec||!otherIsElec)&&commonDivs.length){
            clashErrs.push(`Elective Student Clash on ${activeDay} (${start_time}–${end_time}): ${commonDivs.map(divisionName).join(', ')} students overlap with ${other.subject_code}.`);
          }else if(overlapToks.length){
            clashErrs.push(`Elective Student Clash on ${activeDay} (${start_time}–${end_time}): overlapping students (${overlapToks.join(', ')}) with ${other.subject_code}.`);
          }
        }else if(other.division_id===dayForm.division_id){
          const myFull=!isLab||['ALL','FULL CLASS'].includes(String(dayForm.batch_name||'').trim().toUpperCase());
          const otherFull=other.session_type!=='lab'||['ALL','FULL CLASS'].includes(String(other.batch_name||'').trim().toUpperCase());
          if(myFull||otherFull||other.batch_name===dayForm.batch_name){
            clashErrs.push(`Division/Batch Clash on ${activeDay} (${start_time}–${end_time}): ${div?.name||dayForm.division_id} (${isLab?dayForm.batch_name:'Full Class'}) overlaps with ${other.subject_code} (${other.batch_name||'Full Class'}).`);
          }
        }
      });
      elecSameDay.forEach(eg=>{
        const otherSlots=eg.slot_ids?.length?eg.slot_ids:(eg.start_slot?[Number(eg.start_slot)]:[]);
        if(!otherSlots.includes(sid)) return;
        const isSameCombinedGroup=Boolean(isElec&&dayForm.combined_group_id&&eg.combined_group_id===dayForm.combined_group_id&&String(eg.subject_code||'').toUpperCase()===dayForm.subject_code.trim().toUpperCase());
        if(isSameCombinedGroup) return;
        const egTid=eg.teacher_id||eg.primary_teacher_id;
        if(facIds.includes(egTid)) clashErrs.push(`Global Faculty Clash on ${activeDay} (${start_time}–${end_time}): ${teacherName(egTid)} is assigned to elective ${eg.group_name} (${eg.subject_code}).`);
        if(eg.room_id===dayForm.room_id) clashErrs.push(`Room Clash on ${activeDay} (${start_time}–${end_time}): ${rooms.find(r=>r.id===dayForm.room_id)?.name} is booked for ${eg.group_name}.`);
        const egDivs=eg.shared_divisions?.length?eg.shared_divisions:[eg.division_id];
        if(!isElec && egDivs.includes(dayForm.division_id)){
          clashErrs.push(`Elective Student Clash on ${activeDay} (${start_time}–${end_time}): ${div?.name} students are in ${eg.group_name} (${eg.subject_name}).`);
        }else if(isElec){
          const egAllocs=(eg.student_allocations||[]).map(s=>s.toUpperCase());
          const egTokens=egAllocs.length?egAllocs:egDivs.map(d=>`${d}:${eg.student_group||eg.group_name}`.toUpperCase());
          const overlapToks=myTokens.filter(t=>egTokens.includes(t));
          if(overlapToks.length){
            clashErrs.push(`Elective Student Clash on ${activeDay} (${start_time}–${end_time}): overlapping students (${overlapToks.join(', ')}) with ${eg.group_name}.`);
          }
        }
      });
    });

    if(clashErrs.length){
      setValidation(clashErrs);
      flash('Clash detected! Assignment blocked under strict zero-clash policy.');
      return;
    }

    const effPrimaryDiv=combineTarget?combineTarget.division_id:dayForm.division_id;
    const effDivObj=divisions.find(d=>d.id===effPrimaryDiv)||div;
    const combDivLabels=targetShared.map(id=>`Div ${divisions.find(d=>d.id===id)?.section||id}`).join(' + ');
    const newItem={
      id:effectiveIgnoreId||('DAY_'+activeDay.slice(0,3).toUpperCase()+'_'+Date.now().toString(36).toUpperCase()),
      day:activeDay,
      semester:Number(dayForm.semester||effDivObj?.semester||div.semester),
      division_id:effPrimaryDiv,
      division_name:targetShared.length>1?`SEM ${semLabel(Number(dayForm.semester||effDivObj?.semester))} · ${combDivLabels}`:(effDivObj?.name||effPrimaryDiv),
      session_type:dayForm.session_type,
      subject_category:dayForm.session_type==='theory'?'regular_theory':dayForm.session_type,
      batch_name:isLab?dayForm.batch_name:(isElec?dayForm.student_group.trim():'Full Class'),
      course_id:dayForm.course_id||(combineTarget?.course_id||''),
      subject_name:dayForm.subject_name.trim(),
      subject_code:dayForm.subject_code.trim(),
      primary_teacher_id:dayForm.primary_teacher_id,
      primary_teacher_name:teacherName(dayForm.primary_teacher_id),
      additional_teacher_1_id:isLab?dayForm.additional_teacher_1_id:'',
      additional_teacher_2_id:isLab?dayForm.additional_teacher_2_id:'',
      secondary_teacher_ids:isLab?[dayForm.additional_teacher_1_id,dayForm.additional_teacher_2_id]:[],
      secondary_teacher_names:isLab?[teacherName(dayForm.additional_teacher_1_id),teacherName(dayForm.additional_teacher_2_id)]:[],
      room_id:dayForm.room_id,
      room_name:rooms.find(r=>r.id===dayForm.room_id)?.name||dayForm.room_id,
      start_slot:Number(dayForm.start_slot),
      slot_ids,
      start_time,
      end_time,
      credits:isLab?1:Number(dayForm.credits||3),
      duration_hours:isLab?2:1,
      elective_group_name:isElec?(dayForm.elective_group_name.trim()||dayForm.student_group.trim()):'',
      student_group:isElec?dayForm.student_group.trim():'',
      student_allocations:isElec?mergedAllocs:[],
      shared_divisions:isElec?targetShared:[dayForm.division_id],
      division_counts:isElec?cleanCounts:{},
      combined_student_count:isElec?(mergedCombCount>0?mergedCombCount:undefined):undefined,
      combined_group_id:isElec&&targetShared.length>1?(dayForm.combined_group_id||combineTarget?.combined_group_id||`COMB_${dayForm.subject_code.trim().toUpperCase().replace(/[^A-Z0-9]+/g,'_')}_S${dayForm.semester}`):''
    };
    setDayAssignments(prev=>({
      ...prev,
      [activeDay]:effectiveIgnoreId?prev[activeDay].map(x=>x.id===effectiveIgnoreId?newItem:x):[...(prev[activeDay]||[]),newItem]
    }));
    setUnsavedDays(u=>({...u,[activeDay]:true}));
    setEditingId(null);
    setDayForm(f=>({...f,course_id:'',subject_name:'',subject_code:'',elective_group_name:'',custom_student_ids:'',division_counts:{},combined_group_id:''}));
    setValidation(clashErrs);
    flash(combineTarget
      ?`Combined ${combDivLabels} for ${newItem.subject_code} into ONE session on ${activeDay}! Click "Save ${activeDay}" to persist.`
      :`${editingId?'Updated':'Added'} ${newItem.subject_code} on ${activeDay}. Click "Save ${activeDay}" to persist.`);
  };

  const editDayItem=item=>{
    setEditingId(item.id);
    setDayForm({
      semester:String(item.semester||1),
      division_id:item.division_id,
      session_type:item.session_type||'theory',
      batch_name:item.batch_name||'Full Class',
      course_id:item.course_id||'',
      subject_name:item.subject_name||'',
      subject_code:item.subject_code||'',
      primary_teacher_id:item.primary_teacher_id||'',
      additional_teacher_1_id:item.additional_teacher_1_id||item.secondary_teacher_ids?.[0]||'',
      additional_teacher_2_id:item.additional_teacher_2_id||item.secondary_teacher_ids?.[1]||'',
      room_id:item.room_id||'',
      start_slot:String(item.start_slot||item.slot_ids?.[0]||'1'),
      credits:item.credits||3,
      elective_group_name:item.elective_group_name||'',
      student_group:item.student_group||'Group 1',
      custom_student_ids:(item.student_allocations||[]).join(', '),
      shared_divisions:item.shared_divisions||[item.division_id],
      division_counts:item.division_counts||{},
      combined_group_id:item.combined_group_id||''
    });
  };

  const deleteDayItem=async(day,id)=>{
    const wasSaved=!unsavedDays[day];
    setDayAssignments(prev=>({...prev,[day]:(prev[day]||[]).filter(x=>x.id!==id)}));
    if(editingId===id) setEditingId(null);
    try{
      const r=await fetch(`${API}/api/admin/day-assignments/${day}/${id}`,{method:'DELETE'});
      if(r.ok){
        const j=await r.json();
        if(j.day_status) setDayStatus({...emptyDayStatus,...j.day_status});
        if(j.validation) setGlobalAnalysis(j.validation);
        flash(`Deleted assignment from ${day}.`);
        return;
      }
    }catch{}
    if(wasSaved) setUnsavedDays(u=>({...u,[day]:true}));
    flash(`Removed assignment from ${day}.`);
  };

  const saveSingleDay=async day=>{
    if(busy) return;
    setBusy(true);setValidation([]);
    try{
      const payload={
        assignments:dayAssignments[day]||[],
        ...(dayStatus[day]?.revision!==undefined?{expected_revision:dayStatus[day].revision}:{})
      };
      const r=await fetch(`${API}/api/admin/day-assignments/${day}`,{
        method:'PUT',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(payload)
      });
      const j=await r.json();
      if(!r.ok){
        if(j.detail?.stale_conflict&&j.detail?.days){
          setDayAssignments({...emptyDays,...j.detail.days});
          if(j.detail.day_status) setDayStatus({...emptyDayStatus,...j.detail.day_status});
          setUnsavedDays(u=>({...u,[day]:false}));
        }
        const rawClashes=j.detail?.clashes||j.detail?.violations||[];
        if(rawClashes.length) setValidation(rawClashes.map(c=>c.description||`${c.conflict_type||c.type}: ${c.existing_assignment||''} vs ${c.conflicting_assignment||''}`));
        throw new Error(typeof j.detail==='string'?j.detail:(j.detail?.message||`Could not save ${day}`));
      }
      if(j.days) setDayAssignments({...emptyDays,...j.days});
      if(j.day_status) setDayStatus({...emptyDayStatus,...j.day_status});
      if(j.validation) setGlobalAnalysis(j.validation);
      setUnsavedDays(u=>({...u,[day]:false}));
      flash(`${day} assignments saved (${j.count} rows, rev ${j.revision??''}). Other days preserved. 0 global clashes.`);
    }catch(e){setValidation(prev=>prev.length?prev:[typeof e.message==='string'?e.message:String(e)]);flash(e.message)}finally{setBusy(false)}
  };

  const saveAllDays=async()=>{
    if(busy) return;
    setBusy(true);setValidation([]);
    try{
      const dirty=DAYS.filter(d=>unsavedDays[d]);
      const daysToUpdate=dirty.length?dirty:DAYS;
      const expected_revisions=Object.fromEntries(daysToUpdate.map(d=>[d,dayStatus[d]?.revision??0]));
      const r=await fetch(`${API}/api/admin/day-assignments`,{
        method:'PUT',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({days:dayAssignments,days_to_update:daysToUpdate,expected_revisions})
      });
      const j=await r.json();
      if(!r.ok){
        if(j.detail?.stale_conflict&&j.detail?.days){
          setDayAssignments({...emptyDays,...j.detail.days});
          if(j.detail.day_status) setDayStatus({...emptyDayStatus,...j.detail.day_status});
          setUnsavedDays({});
        }
        const rawClashes=j.detail?.clashes||j.detail?.violations||[];
        if(rawClashes.length) setValidation(rawClashes.map(c=>c.description||`${c.conflict_type||c.type}: ${c.existing_assignment||''} vs ${c.conflicting_assignment||''}`));
        throw new Error(typeof j.detail==='string'?j.detail:(j.detail?.message||'Could not save weekly timetable'));
      }
      if(j.days) setDayAssignments({...emptyDays,...j.days});
      if(j.day_status) setDayStatus({...emptyDayStatus,...j.day_status});
      if(j.validation) setGlobalAnalysis(j.validation);
      setUnsavedDays({});
      flash(`Saved ${daysToUpdate.length} day(s) to database with 0 clashes.`);
    }catch(e){setValidation(prev=>prev.length?prev:[typeof e.message==='string'?e.message:String(e)]);flash(e.message)}finally{setBusy(false)}
  };

  const runAiClashResolution=async()=>{
    setBusy(true);
    try{
      const hasUnsaved=Object.values(unsavedDays).some(Boolean);
      const r=await fetch(API+'/api/admin/ai-clash-resolve',{
        method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(hasUnsaved?{days:dayAssignments}:{})
      });
      const j=await r.json();
      if(!r.ok) throw new Error(typeof j.detail==='string'?j.detail:(j.detail?.message||'AI clash analysis failed'));
      setGlobalAnalysis(j);
      setValidation((j.clashes||[]).map(c=>c.description));
      flash(j.valid?'AI Audit: 0 hard clashes found across all semesters, divisions, labs, and elective groups!':`AI Audit found ${j.hard_clash_count} clash(es) and prepared verified resolution proposals.`);
    }catch(e){flash(e.message)}finally{setBusy(false)}
  };

  const approveResolutionProposal=async(target_uid,patch)=>{
    setBusy(true);
    try{
      const r=await fetch(API+'/api/admin/clash-resolution/apply',{
        method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({target_uid,patch})
      });
      const j=await r.json();
      if(!r.ok) throw new Error(j.detail||'Could not apply proposed correction');
      await refreshGlobalState();
      if(j.analysis){
        setGlobalAnalysis(j.analysis);
        setValidation((j.analysis.clashes||[]).map(c=>c.description));
        flash(j.analysis.valid?'Correction applied & verified! 0 clashes remain — ready to generate.':`Correction applied! ${j.analysis.hard_clash_count} clash(es) remaining.`);
      }
    }catch(e){flash(e.message)}finally{setBusy(false)}
  };

  const generate=async(scopeSemester=null)=>{
    if(busy) return;
    const problems=[];
    if(!data.teachers.length)problems.push('Add at least one faculty member.');
    if(!data.courses.length)problems.push('Add courses before generation.');
    setValidation(problems);
    if(problems.length){flash('Please resolve the highlighted items before generating.');return}
    setBusy(true);
    try{
      // Persist ONLY genuinely dirty days; NEVER blindly overwrite clean DB days from React state
      const dirtyDays=DAYS.filter(d=>unsavedDays[d]);
      let latestDaysMap=dayAssignments;
      let latestElecs=electiveGroups;
      if(dirtyDays.length>0){
        const expected_revisions=Object.fromEntries(dirtyDays.map(d=>[d,dayStatus[d]?.revision??0]));
        const saveRes=await fetch(`${API}/api/admin/day-assignments`,{
          method:'PUT',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({days:dayAssignments,days_to_update:dirtyDays,expected_revisions})
        });
        const saveJson=await saveRes.json();
        if(!saveRes.ok){
          const rawC=saveJson.detail?.clashes||saveJson.detail?.violations||[];
          if(rawC.length) setValidation(rawC.map(c=>c.description||`${c.conflict_type||c.type}: ${c.existing_assignment||''}`));
          throw new Error(typeof saveJson.detail==='string'?saveJson.detail:(saveJson.detail?.message||'Weekly assignment validation failed'));
        }
        if(saveJson.days){setDayAssignments({...emptyDays,...saveJson.days});latestDaysMap=saveJson.days}
        if(saveJson.day_status) setDayStatus({...emptyDayStatus,...saveJson.day_status});
        if(saveJson.validation) setGlobalAnalysis(saveJson.validation);
        setUnsavedDays({});
      }else{
        const [daR,egR]=await Promise.all([fetch(`${API}/api/admin/day-assignments`),fetch(`${API}/api/admin/elective-groups`)]);
        if(daR.ok){
          const daJ=await daR.json();
          if(daJ.days){latestDaysMap=daJ.days;setDayAssignments({...emptyDays,...daJ.days})}
          if(daJ.status) setDayStatus({...emptyDayStatus,...daJ.status});
        }
        if(egR.ok){latestElecs=await egR.json();setElectiveGroups(latestElecs)}
      }

      const allWeeklyAssignments=DAYS.flatMap(d=>(latestDaysMap?.[d]||[]));
      const payload={
        ...data,
        ...(allWeeklyAssignments.length||latestElecs.length?{day_assignments:allWeeklyAssignments,elective_groups:latestElecs}:{}),
        ...(scopeSemester?{scope_semester:Number(scopeSemester)}:{}),
        courses:data.courses.map(c=>{
          const a=allocations[c.id]||{};
          const div=data.divisions.find(v=>v.id===c.division_id);
          return {
            ...c,
            primary_teacher_id:a.teacher||c.primary_teacher_id,
            credits:courseCredits(c),
            secondary_teacher_ids:c.type==='lab'
              ?[a.additional1,a.additional2].filter(Boolean)
              :(c.secondary_teacher_ids||[]),
            preferred_day:a.day||c.preferred_day||null,
            preferred_start_slot:a.slot?Number(a.slot):(c.preferred_start_slot??null),
            preferred_room_id:a.room||c.preferred_room_id||(!['lab'].includes(c.type)?(div?.default_room_id||null):null)
          };
        })
      };
      const r=await fetch(API+'/api/timetable/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
      const j=await r.json();
      if(!r.ok){
        if(j.detail && typeof j.detail==='object'){
          const clashes=(j.detail.clashes?.length?j.detail.clashes:(j.detail.violations||[])).map((c,idx)=>({
            id:c.id||`VIO_${idx}`,
            title:c.title||c.conflict_type||c.type||'Hard Constraint Violation',
            clash_type:c.clash_type||c.conflict_type||c.type||'hard_violation',
            day:c.day||'',
            time_range:c.time_range||c.time||'',
            description:c.description||`${c.conflict_type||c.type||'Violation'}: ${c.existing_assignment||''} ${c.conflicting_assignment?`vs ${c.conflicting_assignment}`:''}`,
            involved_records:c.involved_records||[],
            proposals:c.proposals||[],
            semester:c.semester,
            division:c.division,
            subject:c.subject,
            involved_entity:c.involved_entity,
            existing_assignment:c.existing_assignment,
            conflicting_assignment:c.conflicting_assignment
          }));
          setGlobalAnalysis({
            status:'CLASHES_FOUND',
            valid:false,
            hard_clash_count:j.detail.hard_clash_count||clashes.length,
            summary:j.detail.summary||{},
            clashes,
            soft_warnings:j.detail.soft_warnings||[],
            recommendations:j.detail.recommendations||[],
            agent_reasoning_log:j.detail.agent_reasoning_log||[]
          });
          setValidation(clashes.map(c=>c.description));
          throw new Error(j.detail.message||'Generation blocked due to genuine hard constraint violations.');
        }
        throw new Error(j.detail||'Timetable generation failed');
      }
      setResult(j);setPage('generated');
      flash(scopeSemester?`Regenerated Semester ${semLabel(Number(scopeSemester))} while preserving all other semesters (0 clashes).`:'Weekly timetable generated using all saved Monday–Saturday assignments and elective groups (0 clashes).');
    }catch(e){flash('Generation blocked: '+e.message)}finally{setBusy(false)}
  };

 const addFaculty=()=>{
   if(!newFaculty.id.trim()||!newFaculty.name.trim()){flash('Enter a faculty ID and name.');return}
   if(teachers.some(t=>t.id===newFaculty.id)){flash('Faculty ID already exists.');return}
   const next=[...teachers,{...newFaculty,department:'CSE',max_daily_hours:4,max_weekly_hours:16,concession_hours:0}];
   setData(d=>({...d,teachers:next}));
   persistTeachers(next);
   setNewFaculty({id:'',name:'',designation:'Assistant Professor',email:''});
   flash('Faculty added and saved.');
 };

 const removeFaculty=id=>{
   if(courses.some(c=>c.primary_teacher_id===id)){flash('This faculty member is assigned to one or more courses. Reassign those courses first.');return}
   const next=teachers.filter(t=>t.id!==id);
   setData(d=>({...d,teachers:next}));
   persistTeachers(next);
   flash('Faculty removed.');
 };

 const addCourse=()=>{
   if(!newCourse.id||!newCourse.name||!newCourse.code||!newCourse.primary_teacher_id){flash('Complete course ID, name, code and faculty.');return}
   if(courses.some(c=>c.id===newCourse.id)){flash('Course ID already exists.');return}
   const cat=newCourse.subject_category||'regular_theory';
   const baseType=cat==='lab'?'lab':(newCourse.type==='lab'?'lab':'theory');
   const etype=cat==='open_elective'?'open':(cat==='department_elective'?'department':null);
   const newItem={...newCourse,type:baseType,subject_category:cat,elective_type:etype,lecture_hours:+newCourse.lecture_hours,tutorial_hours:+newCourse.tutorial_hours,practical_hours:+newCourse.practical_hours,credits:baseType==='lab'?1:+newCourse.credits,consecutive_slots:baseType==='lab'?2:+newCourse.consecutive_slots};
   if(newItem.type==='lab'){
     const candidates=teachers.filter(t=>t.id!==newItem.primary_teacher_id).sort((a,b)=>facultyLoad(a.id)-facultyLoad(b.id));
     setAlloc(newItem.id,'additional1',candidates[0]?.id||'');
     setAlloc(newItem.id,'additional2',candidates[1]?.id||'');
   }
   const next=[...courses,newItem];
   setData(d=>({...d,courses:next}));
   persistCourses(next);
   setNewCourse({...newCourse,id:'',name:'',code:''});
   flash('Course added and saved.');
 };

 const addElective=()=>{
   if(!newElective.name||!newElective.code||!newElective.primary_teacher_id){flash('Enter elective name, code and faculty.');return}
   const id='OPEN_'+newElective.code.toUpperCase().replace(/[^A-Z0-9]/g,'_');
   if(courses.some(c=>c.id===id)){flash('That elective code already exists.');return}
   const next=[...courses,{id,name:newElective.name,code:newElective.code,division_id:newElective.division_id,primary_teacher_id:newElective.primary_teacher_id,type:'theory',subject_category:'open_elective',elective_type:'open',lecture_hours:2,tutorial_hours:0,practical_hours:0,credits:2,consecutive_slots:1,elective_group:'OPEN_ELECTIVE_'+newElective.division_id,batch_mode:'full',target_batches:[],secondary_teacher_ids:[]}];
   setData(d=>({...d,courses:next}));
   persistCourses(next);
   setNewElective({name:'',code:'',division_id:'SEM5_DIV_A',primary_teacher_id:''});
   flash('Open elective added and saved.');
 };

 const saveDynamicElectiveGroup=async(strict=true)=>{
   if(!groupForm.group_name.trim()||!groupForm.subject_code.trim()||!groupForm.subject_name.trim()){
     flash('Enter Group Name, Subject Code, and Subject Name.');return;
   }
   const hasAnySched=Boolean(groupForm.day||groupForm.room_id||groupForm.start_slot);
   if(hasAnySched&&(!groupForm.teacher_id||!groupForm.room_id||!groupForm.day||!groupForm.start_slot)){
     flash('When scheduling time/room now, complete Faculty, Room, Day, and Start Time.');return;
   }
   const customTokens=(groupForm.custom_student_ids||'').split(',').map(s=>s.trim()).filter(Boolean);
   const combinedAllocs=[...new Set([...(groupForm.student_allocations||[]),...customTokens])];
   const activeShared=groupForm.shared_divisions?.length?groupForm.shared_divisions:[groupForm.division_id];
   const cleanedCounts={};
   let combinedCount=0;
   activeShared.forEach(did=>{
     const cnt=Number(groupForm.division_counts?.[did]||0);
     if(cnt>0){cleanedCounts[did]=cnt;combinedCount+=cnt}
   });
   const payload={
     ...(editingGroupId?{id:editingGroupId}:{}),
     group_name:groupForm.group_name.trim(),
     elective_type:groupForm.elective_type,
     semester:Number(groupForm.semester),
     division_id:groupForm.division_id,
     shared_divisions:activeShared,
     division_counts:cleanedCounts,
     combined_student_count:combinedCount>0?combinedCount:undefined,
     course_id:groupForm.course_id||'',
     subject_code:groupForm.subject_code.trim(),
     subject_name:groupForm.subject_name.trim(),
     student_group:groupForm.student_group.trim()||groupForm.group_name.trim(),
     student_allocations:combinedAllocs,
     teacher_id:groupForm.teacher_id,
     room_id:groupForm.room_id,
     day:groupForm.day,
     start_slot:Number(groupForm.start_slot),
     slot_ids:[Number(groupForm.start_slot)],
     credits:Number(groupForm.credits||3),
     strict
   };
   setBusy(true);
   try{
     const url=editingGroupId?`${API}/api/admin/elective-groups/${editingGroupId}`:`${API}/api/admin/elective-groups`;
     const r=await fetch(url,{method:editingGroupId?'PUT':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
     const j=await r.json();
     if(!r.ok){
       const msg=typeof j.detail==='string'?j.detail:(j.detail?.clashes?.[0]?.description||j.detail?.message||'Could not save elective group');
       setValidation(j.detail?.clashes?j.detail.clashes.map(c=>c.description):[msg]);
       flash(msg);return;
     }
     await refreshGlobalState();
     setEditingGroupId(null);
     setGroupForm(g=>({...g,group_name:'',course_id:'',subject_code:'',subject_name:'',division_counts:{},student_allocations:[],custom_student_ids:''}));
     setValidation((j.validation?.clashes||[]).map(c=>c.description));
     flash(j.valid?`Saved elective group "${payload.group_name}" with 0 clashes.`:`Saved "${payload.group_name}", BUT clash(es) detected — review Global Clash panel!`);
   }catch(e){flash(e.message)}finally{setBusy(false)}
 };

 const deleteDynamicElectiveGroup=async id=>{
   setBusy(true);
   try{
     const r=await fetch(`${API}/api/admin/elective-groups/${id}`,{method:'DELETE'});
     if(r.ok){await refreshGlobalState();flash('Elective group deleted (laboratory and day-wise assignments preserved).')}
   }catch(e){flash(e.message)}finally{setBusy(false)}
 };

 const nav=[['overview','Overview',LayoutDashboard],['students','Student view',GraduationCap],['faculty','Faculty view',UserRound],['facultyManage','Faculty management',Users],['courses','Course management',BookOpen],['rooms','Room & Lab Management',Building2],['electives','Open electives',BookMarked],['allocation','Timetable allocation',CalendarDays],['generated','Generated timetables',Sparkles],['advanced','Advanced administration',Settings2]];
 const selected=nav.find(n=>n[0]===page);

 return <div className="app-shell">
  <aside className={'sidebar '+(mobile?'show':'')}>
   <div className="brand"><div className="brand-mark"><GraduationCap size={23}/></div><div><b>CampusFlow</b><small>SDMCET · CSE</small></div><button className="mobile-close" onClick={()=>setMobile(false)}><X/></button></div>
   <div className="side-label">WORKSPACE</div>
   {nav.map(([id,label,Icon])=><button key={id} className={'nav-link '+(page===id?'active':'')} onClick={()=>{setPage(id);setMobile(false)}}><Icon size={18}/><span>{label}</span>{id==='generated'&&result&&<i className="nav-dot"/>}</button>)}
   <div className="sidebar-bottom"><div className="connection"><span className={'status-dot '+(health==='online'?'online':'')}/><div><b>{health==='online'?'Backend connected':'Backend offline'}</b><small>{API}</small></div></div><div className="side-foot">SDM College of Engineering & Technology<br/>Dharwad · Academic workspace</div></div>
  </aside>
  {mobile&&<div className="scrim" onClick={()=>setMobile(false)}/>}
  <main className="main-area">
   <header className="topbar"><button className="menu-btn" onClick={()=>setMobile(true)}><Menu/></button><div className="crumb">CampusFlow <span>/</span> {selected?.[1]||'Dashboard'}</div><div className="top-actions"><span className="academic-pill">ODD AY 2026–27</span><div className="avatar">A</div><div className="admin-tag">Administrator</div></div></header>
   <div className="content">
    {notice&&<div className="toast"><AlertCircle size={17}/>{notice}<button onClick={()=>setNotice('')}><X size={15}/></button></div>}
    {!loaded&&<div className="loading-card"><RefreshCw className="spin" size={22}/><b>Connecting to SDMCET backend…</b><span>Fetching faculty, courses, divisions, rooms and period timings.</span></div>}

    {/* OVERVIEW */}
    {loaded&&page==='overview'&&<><PageTitle eyebrow="YOUR ACADEMIC WORKSPACE" title="Good day, Administrator" sub="Manage academic resources and prepare clash-checked timetables across all supported semesters."/>
    <div className="hero-panel"><div><span className="eyebrow pale">SDMCET · COMPUTER SCIENCE & ENGINEERING</span><h2>One campus. One coordinated timetable.</h2><p>Configure faculty, courses and resources, then generate the complete timetable for every supported semester in one run.</p><button className="btn-white" onClick={()=>setPage('allocation')}>Configure timetable <ArrowRight size={16}/></button></div><div className="hero-art"><div className="art-circle"><CalendarDays size={58}/></div><span className="art-chip chip-one">All semesters</span><span className="art-chip chip-two">CSE · SDMCET</span></div></div>
    <div className="stats-grid"><Stat icon={Users} label="Faculty members" value={teachers.length} tone="sage"/><Stat icon={BookOpen} label="Courses available" value={courses.length} tone="peach"/><Stat icon={Building2} label="Classrooms & labs" value={rooms.length} tone="cream"/><Stat icon={GraduationCap} label="Divisions supported" value={divisions.length} tone="lavender"/></div>
    <div className="two-col"><section className="panel"><div className="panel-head"><div><h3>Semester coverage</h3><p>Divisions available in the backend dataset</p></div><span className="soft-tag">CSE</span></div><div className="semester-list">{SEMS.map(s=><div className="semester-row" key={s}><div className="sem-bubble">S{s}</div><div><b>Semester {semLabel(s)}</b><small>{divisions.filter(d=>d.semester===s).map(d=>d.section).join(' · ')||'No divisions'}</small></div><span className="row-count">{divisions.filter(d=>d.semester===s).length} divisions</span></div>)}</div></section>
    <section className="panel"><div className="panel-head"><div><h3>Quick actions</h3><p>Jump into your common tasks</p></div></div><div className="quick-actions"><Quick icon={Users} title="Manage faculty" sub="View roster & edit workload" onClick={()=>setPage('facultyManage')}/><Quick icon={BookOpen} title="Manage courses" sub="Edit courses and faculty mapping" onClick={()=>setPage('courses')}/><Quick icon={Building2} title="Room & Lab Management" sub="Manage classrooms & laboratories" onClick={()=>setPage('rooms')}/><Quick icon={CalendarDays} title="Build timetable" sub="Review allocations for all semesters" onClick={()=>setPage('allocation')}/></div></section></div></>}

    {/* STUDENT VIEW */}
    {loaded&&page==='students'&&<><PageTitle eyebrow="STUDENT PORTAL" title="Your class timetable" sub="Choose your semester and division to view only that class schedule."/>
    <section className="panel filter-panel"><Field label="Semester"><select value={studentSem} onChange={e=>{setStudentSem(e.target.value);const d=divisions.find(x=>String(x.semester)===e.target.value);if(d)setStudentDiv(d.id)}}>{SEMS.map(s=><option value={s} key={s}>Semester {semLabel(s)}</option>)}</select></Field><Field label="Division"><select value={studentDiv} onChange={e=>setStudentDiv(e.target.value)}>{divisions.filter(d=>String(d.semester)===studentSem).map(d=><option key={d.id} value={d.id}>{d.name} · Division {d.section}</option>)}</select></Field><button className="btn-primary" onClick={()=>loadDivision(studentDiv)} disabled={busy}>View timetable <ArrowRight size={16}/></button></section>
    <Timetable data={result?.division_view?.[studentDiv]||[]} courses={courses} slots={slots} rooms={rooms} division={divisions.find(d=>d.id===studentDiv)} divisionId={studentDiv} title={divisionName(studentDiv)} empty={!result?.division_view?.[studentDiv]} onPrint={()=>window.print()}/></>}

    {/* FACULTY VIEW */}
    {loaded&&page==='faculty'&&<><PageTitle eyebrow="FACULTY PORTAL" title="Faculty timetable & workload" sub="Select a faculty member to view their personal teaching schedule and weekly workload."/>
    <section className="panel filter-panel"><Field label="Select faculty"><select value={facultyId} onChange={e=>setFacultyId(e.target.value)}>{teachers.map(t=><option value={t.id} key={t.id}>{t.name} · {t.designation||'Faculty'}</option>)}</select></Field><button className="btn-primary" onClick={()=>loadFaculty(facultyId)} disabled={busy||!facultyId}>View my timetable <ArrowRight size={16}/></button></section>
    {facultyClasses.length>0&&<><div className="stats-grid compact"><Stat icon={CalendarDays} label="Assigned sessions" value={new Set(facultyClasses.map(c=>`${c.day}|${c.is_lab?`${c.course_id}|${c.batch_name}`:`${c.slot_id}|${c.course_id}`}`)).size} tone="sage"/><Stat icon={Clock3} label="Scheduled hours" value={facultyClasses.length} tone="peach"/><Stat icon={BookOpen} label="Courses handled" value={new Set(facultyClasses.map(c=>c.course_id)).size} tone="cream"/></div><Timetable data={facultyClasses} courses={courses} slots={slots} rooms={rooms} isFacultyView={true} title={teachers.find(t=>t.id===facultyId)?.name||'Faculty timetable'} empty={false} onPrint={()=>window.print()}/></>}</>}

    {/* FACULTY MANAGEMENT */}
    {loaded&&page==='facultyManage'&&<><PageTitle eyebrow="PEOPLE & RESOURCES" title="Faculty management" sub="Maintain the faculty roster and review or update faculty workload limits permanently."/>
    <section className="panel"><div className="panel-head"><div><h3>Add faculty member</h3><p>New records are included when you submit the next timetable generation request.</p></div></div>
    <div className="form-grid four"><Field label="Faculty ID"><input placeholder="e.g. T_NEW" value={newFaculty.id} onChange={e=>setNewFaculty({...newFaculty,id:e.target.value})}/></Field><Field label="Full name"><input placeholder="Faculty name" value={newFaculty.name} onChange={e=>setNewFaculty({...newFaculty,name:e.target.value})}/></Field><Field label="Designation"><input value={newFaculty.designation} onChange={e=>setNewFaculty({...newFaculty,designation:e.target.value})}/></Field><Field label="Email"><input type="email" placeholder="name@sdmcet.ac.in" value={newFaculty.email} onChange={e=>setNewFaculty({...newFaculty,email:e.target.value})}/></Field></div>
    <button className="btn-primary mt" onClick={addFaculty}><Plus size={16}/> Add faculty</button></section>
    <section className="panel mt-panel"><div className="panel-head"><div><h3>Faculty directory &amp; workload</h3><p>{teachers.length} faculty members · assigned hours/periods from saved timetables &amp; editable weekly/daily workload caps</p></div><span className="soft-tag">{teachers.length} FACULTY</span></div>
    <div className="table-wrap"><table><thead><tr><th>Faculty</th><th>Designation</th><th>Faculty ID</th><th>Assigned Teaching</th><th>Total Workload Limit</th><th>Actions</th></tr></thead><tbody>{teachers.map(t=>{
      const wl=getTeacherWorkloadInfo(t);
      const isEditing=editingWorkloadId===t.id;
      const pct=Math.min(100,Math.round((wl.displayHours/Math.max(1,wl.maxWeekly))*100));
      return <React.Fragment key={t.id}>
        <tr>
          <td><div className="person-cell"><div className="person-avatar">{t.name.split(' ').slice(-1)[0][0]}</div><div><b>{t.name}</b><small className="subline">{t.department||'CSE'} {t.email?`· ${t.email}`:''}</small></div></div></td>
          <td>{t.designation}</td>
          <td><code>{t.id}</code></td>
          <td>
            <b>{wl.displayHours} hrs</b> <span style={{color:'#64748b',fontSize:12}}>({wl.assignedHours>0?`${wl.assignedSessions} saved periods`:`${wl.generatedHours} scheduled periods`})</span>
            <div style={{marginTop:5,height:6,width:120,background:'#e2e8f0',borderRadius:999,overflow:'hidden'}}>
              <div style={{height:'100%',width:`${pct}%`,background:wl.overloaded?'#dc2626':'#527458'}}/>
            </div>
          </td>
          <td>
            <b>{wl.maxWeekly} hrs/week</b>
            <small className="subline">Daily max: {wl.maxDaily} hrs{wl.concession>0?` · Concession: ${wl.concession} hrs`:''}</small>
            <span className={`status-pill ${wl.overloaded?'inactive':'active'}`} style={{marginTop:4}}>
              {wl.overloaded?`Overloaded (+${wl.displayHours-wl.maxWeekly} hrs)`:`${wl.remaining} hrs remaining`}
            </span>
          </td>
          <td><div style={{display:'flex',gap:6,alignItems:'center'}}>
            <button type="button" className="btn-outline" style={{padding:'5px 10px',fontSize:12}} onClick={()=>isEditing?setEditingWorkloadId(null):startEditWorkload(t)}><Pencil size={13}/> {isEditing?'Close':'Edit Workload'}</button>
            <button className="icon-btn danger" title="Remove faculty" onClick={()=>removeFaculty(t.id)}><Trash2 size={16}/></button>
          </div></td>
        </tr>
        {isEditing&&<tr style={{background:'#f7faf6'}}>
          <td colSpan={6}>
            <div style={{padding:'8px 4px',display:'flex',flexWrap:'wrap',gap:12,alignItems:'flex-end'}}>
              <div style={{minWidth:180}}>
                <strong style={{fontSize:13}}>{t.name}</strong>
                <small className="subline">ID: <code>{t.id}</code> · {t.department||'CSE'} (locked)</small>
              </div>
              <Field label="Weekly Workload Limit (hrs)">
                <input type="number" min="1" max="48" value={workloadForm.max_weekly_hours} onChange={e=>setWorkloadForm({...workloadForm,max_weekly_hours:e.target.value})} style={{width:140}}/>
              </Field>
              <Field label="Daily Max Hours">
                <input type="number" min="1" max="12" value={workloadForm.max_daily_hours} onChange={e=>setWorkloadForm({...workloadForm,max_daily_hours:e.target.value})} style={{width:120}}/>
              </Field>
              <Field label="Concession Hours">
                <input type="number" min="0" max="24" value={workloadForm.concession_hours} onChange={e=>setWorkloadForm({...workloadForm,concession_hours:e.target.value})} style={{width:120}}/>
              </Field>
              <button type="button" className="btn-primary" disabled={busy} onClick={()=>saveTeacherWorkload(t.id)}><CheckCircle2 size={15}/> Save Workload</button>
              <button type="button" className="btn-outline" onClick={()=>setEditingWorkloadId(null)}>Cancel</button>
            </div>
          </td>
        </tr>}
      </React.Fragment>;
    })}</tbody></table></div></section></>}

    {/* ROOM & LAB MANAGEMENT */}
    {loaded&&page==='rooms'&&(()=>{
      const allRoomsList=managedRooms.length?managedRooms:rooms;
      const roomCount=allRoomsList.length;
      const classroomCount=allRoomsList.filter(r=>r.type!=='lab').length;
      const labCount=allRoomsList.filter(r=>r.type==='lab').length;
      const activeRoomCount=allRoomsList.filter(r=>r.active!==false).length;
      const filteredRooms=allRoomsList
        .filter(r=>roomFilter==='all'||(roomFilter==='lab'?r.type==='lab':r.type!=='lab'))
        .filter(r=>`${r.name||''} ${r.id||''} ${r.department||''} ${r.building||''}`.toLowerCase().includes(roomSearch.trim().toLowerCase()))
        .sort((a,b)=>String(a.type).localeCompare(String(b.type))||String(a.name).localeCompare(String(b.name)));
      return <><PageTitle eyebrow="INFRASTRUCTURE & RESOURCES" title="Room & Lab Management" sub="Add, edit, activate, and safely remove classrooms and laboratories while protecting existing timetable assignments."/>
      <div className="stats-grid">
        <Stat icon={Building2} label="Total rooms & labs" value={roomCount} tone="sage"/>
        <Stat icon={BookOpen} label="Classrooms" value={classroomCount} tone="cream"/>
        <Stat icon={FlaskConical} label="Laboratories" value={labCount} tone="peach"/>
        <Stat icon={CheckCircle2} label="Active resources" value={activeRoomCount} tone="lavender"/>
      </div>
      <section className="panel">
        <div className="panel-head">
          <div>
            <h3>{editingRoomId?'Edit Room / Laboratory':'Add New Classroom or Laboratory'}</h3>
            <p>All changes save permanently in the database and immediately sync with timetable scheduling.</p>
          </div>
          {editingRoomId&&<span className="soft-tag">Editing {editingRoomId}</span>}
        </div>
        <div className="form-grid four">
          <Field label="Room / Lab Name or Number">
            <input placeholder="e.g. Hall No. 25 or AI Lab" value={roomForm.name} onChange={e=>setRoomForm({...roomForm,name:e.target.value})}/>
          </Field>
          <Field label="Type">
            <select value={roomForm.type} onChange={e=>setRoomForm({...roomForm,type:e.target.value})}>
              <option value="theory">Classroom</option>
              <option value="lab">Laboratory</option>
              {editingRoomId&&roomForm.type==='seminar_hall'&&<option value="seminar_hall">Seminar Hall</option>}
              {editingRoomId&&roomForm.type==='drawing_hall'&&<option value="drawing_hall">Drawing Hall</option>}
            </select>
          </Field>
          <Field label="Capacity (Seats)">
            <input type="number" min="1" max="1000" value={roomForm.capacity} onChange={e=>setRoomForm({...roomForm,capacity:e.target.value})}/>
          </Field>
          <Field label="Status">
            <select value={roomForm.active?'active':'inactive'} onChange={e=>setRoomForm({...roomForm,active:e.target.value==='active'})}>
              <option value="active">Active (Schedulable)</option>
              <option value="inactive">Inactive</option>
            </select>
          </Field>
          <Field label="Department">
            <input placeholder="e.g. CSE or Chemistry" value={roomForm.department} onChange={e=>setRoomForm({...roomForm,department:e.target.value})}/>
          </Field>
          <Field label="Building / Block">
            <input placeholder="e.g. CSE Block" value={roomForm.building} onChange={e=>setRoomForm({...roomForm,building:e.target.value})}/>
          </Field>
          <Field label="Room ID (optional on add)">
            <input placeholder="Auto-generated if empty" value={roomForm.id} disabled={Boolean(editingRoomId)} onChange={e=>setRoomForm({...roomForm,id:e.target.value})}/>
          </Field>
          <Field label="Facilities (optional)">
            <input placeholder="e.g. Projector, 60 Systems" value={roomForm.facilities} onChange={e=>setRoomForm({...roomForm,facilities:e.target.value})}/>
          </Field>
        </div>
        <div style={{display:'flex',gap:10,marginTop:12,flexWrap:'wrap'}}>
          <button type="button" className="btn-primary" disabled={busy} onClick={saveManagedRoom}>
            {editingRoomId?<><CheckCircle2 size={16}/> Update Room / Lab</>:<><Plus size={16}/> Add Classroom / Lab</>}
          </button>
          {editingRoomId&&<button type="button" className="btn-outline" onClick={()=>{setEditingRoomId(null);setRoomForm({id:'',name:'',type:'theory',capacity:'70',department:'CSE',building:'CSE Block',facilities:'',active:true})}}>Cancel Edit</button>}
        </div>
      </section>
      <section className="panel mt-panel">
        <div className="panel-head">
          <div>
            <h3>Classrooms &amp; Laboratories Directory</h3>
            <p>Showing {filteredRooms.length} of {roomCount} saved rooms &amp; laboratories</p>
          </div>
          <div style={{display:'flex',gap:8,alignItems:'center',flexWrap:'wrap'}}>
            <div className="day-choice-menu" style={{marginBottom:0}}>
              <button type="button" className={roomFilter==='all'?'active':''} onClick={()=>setRoomFilter('all')}>All ({roomCount})</button>
              <button type="button" className={roomFilter==='theory'?'active':''} onClick={()=>setRoomFilter('theory')}>Classrooms ({classroomCount})</button>
              <button type="button" className={roomFilter==='lab'?'active':''} onClick={()=>setRoomFilter('lab')}>Laboratories ({labCount})</button>
            </div>
            <div className="searchbox"><Search size={15}/><input placeholder="Search rooms…" value={roomSearch} onChange={e=>setRoomSearch(e.target.value)}/></div>
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Room / Lab Name</th><th>Type</th><th>Capacity</th><th>Department &amp; Facilities</th><th>Timetable Usage</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {filteredRooms.map(r=>{
                const usages=roomUsageList(r.id);
                const facs=Array.isArray(r.facilities)?r.facilities.join(', '):(r.facilities||'');
                return <tr key={r.id}>
                  <td><b>{r.name}</b><small className="subline"><code>{r.id}</code></small></td>
                  <td><span className="soft-tag">{r.type==='lab'?'Laboratory':(r.type==='seminar_hall'?'Seminar Hall':'Classroom')}</span></td>
                  <td><b>{r.capacity}</b> seats</td>
                  <td>{r.department||'CSE'} · {r.building||'CSE Block'}<small className="subline">{facs||'Standard setup'}</small></td>
                  <td>{usages.length?<span title={usages.join('\n')}><b>Assigned ({usages.length})</b><small className="subline">{usages[0]}</small></span>:<span style={{color:'#64748b'}}>Unassigned</span>}</td>
                  <td><span className={`status-pill ${r.active===false?'inactive':'active'}`}>{r.active===false?'Inactive':'Active'}</span></td>
                  <td><div style={{display:'flex',gap:6,alignItems:'center',flexWrap:'wrap'}}>
                    <button type="button" className="icon-btn" title="Edit room details" onClick={()=>{setEditingRoomId(r.id);setRoomForm({id:r.id,name:r.name,type:r.type==='classroom'?'theory':(r.type||'theory'),capacity:String(r.capacity||70),department:r.department||'CSE',building:r.building||'CSE Block',facilities:facs,active:r.active!==false})}}><Pencil size={15}/></button>
                    <button type="button" className="btn-outline" style={{padding:'4px 9px',fontSize:11}} disabled={busy} onClick={()=>toggleManagedRoomStatus(r)}>{r.active===false?'Activate':'Deactivate'}</button>
                    <button type="button" className="icon-btn danger" title={usages.length?'Assigned in timetable (cannot delete)':'Delete unassigned room'} onClick={()=>deleteManagedRoom(r)}><Trash2 size={15}/></button>
                  </div></td>
                </tr>;
              })}
              {filteredRooms.length===0&&<tr><td colSpan={7} style={{textAlign:'center',color:'#64748b',padding:24}}>No rooms or laboratories match the current filter.</td></tr>}
            </tbody>
          </table>
        </div>
      </section></>;
    })()}

    {/* COURSE MANAGEMENT */}
    {loaded&&page==='courses'&&<><PageTitle eyebrow="ACADEMIC CATALOGUE" title="Course management" sub="Create courses, classify subject categories (Regular Theory, Laboratory, Open Elective, Department Elective), and map faculty."/>
    <section className="panel"><div className="panel-head"><div><h3>Add a course</h3><p>Enter course information, category, and faculty responsibility.</p></div></div>
    <div className="form-grid four"><Field label="Course ID"><input placeholder="e.g. CSE501" value={newCourse.id} onChange={e=>setNewCourse({...newCourse,id:e.target.value})}/></Field><Field label="Course code"><input placeholder="22UCS501" value={newCourse.code} onChange={e=>setNewCourse({...newCourse,code:e.target.value})}/></Field><Field label="Course name"><input placeholder="Course title" value={newCourse.name} onChange={e=>setNewCourse({...newCourse,name:e.target.value})}/></Field><Field label="Semester / division"><select value={newCourse.division_id} onChange={e=>setNewCourse({...newCourse,division_id:e.target.value})}>{divisions.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></Field><Field label="Subject category"><select value={newCourse.subject_category||'regular_theory'} onChange={e=>{const cat=e.target.value;setNewCourse({...newCourse,subject_category:cat,type:cat==='lab'?'lab':'theory'})}}><option value="regular_theory">Regular Theory</option><option value="lab">Laboratory</option><option value="open_elective">Open Elective</option><option value="department_elective">Department / Professional Elective</option></select></Field><Field label="Faculty"><select value={newCourse.primary_teacher_id} onChange={e=>setNewCourse({...newCourse,primary_teacher_id:e.target.value})}><option value="">Choose faculty</option>{teachers.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></Field><Field label="Lecture hours"><input type="number" min="0" value={newCourse.lecture_hours} onChange={e=>setNewCourse({...newCourse,lecture_hours:e.target.value})}/></Field><Field label="Practical hours"><input type="number" min="0" value={newCourse.practical_hours} onChange={e=>setNewCourse({...newCourse,practical_hours:e.target.value})}/></Field></div>
    <button className="btn-primary mt" onClick={addCourse}><Plus size={16}/> Add course</button></section>
    <section className="panel mt-panel"><div className="panel-head"><div><h3>Course catalogue</h3><p>Edit faculty mapping and subject category before generation.</p></div><div className="searchbox"><Search size={15}/><input placeholder="Search courses…" value={courseSearch} onChange={e=>setCourseSearch(e.target.value)}/></div></div>
    <div className="table-wrap"><table><thead><tr><th>Course</th><th>Semester / division</th><th>Faculty assignment</th><th>Subject Category</th><th>L–T–P &amp; Scheme</th><th></th></tr></thead><tbody>{filteredCourses.map(c=><tr key={c.id}><td><b>{c.name}</b><small className="subline">{c.code} · {c.id}</small></td><td>{divisionName(c.division_id)}</td><td><select className="table-select" value={c.primary_teacher_id} onChange={e=>{updateCourse(c.id,{primary_teacher_id:e.target.value});setAlloc(c.id,'teacher',e.target.value)}}><option value="">Unassigned</option>{teachers.map(t=><option value={t.id} key={t.id}>{t.name}</option>)}</select></td><td><select className="table-select" value={courseCategory(c)} onChange={e=>{const cat=e.target.value;updateCourse(c.id,{subject_category:cat,type:cat==='lab'?'lab':'theory',elective_type:cat==='open_elective'?'open':(cat==='department_elective'?'department':null)})}}><option value="regular_theory">Regular Theory</option><option value="lab">Laboratory</option><option value="open_elective">Open Elective</option><option value="department_elective">Department / Professional Elective</option></select></td><td>{c.lecture_hours||0}–{c.tutorial_hours||0}–{c.practical_hours||0}<small className="subline">{courseCredits(c)} cr · {c.scheme||'2026-27'}</small></td><td><button className="icon-btn danger" onClick={()=>{const next=courses.filter(x=>x.id!==c.id);setData(d=>({...d,courses:next}));persistCourses(next)}}><Trash2 size={16}/></button></td></tr>)}</tbody></table></div></section>
    {schemes&&<section className="panel mt-panel"><div className="panel-head"><div><h3>Official SDMCET First-Year CSE Curriculum (AY {schemes.academic_year})</h3><p>Synchronized with BoS/Academic Council I &amp; II Semester Scheme ({schemes.scheme}). Older upper-semester schemes remain preserved.</p></div><span className="soft-tag">20 + 20 CREDITS</span></div>
    <div className="two-col">{[1,2].map(semNum=><div key={semNum}><h4 style={{margin:'0 0 8px'}}>Semester {semLabel(semNum)} ({semNum===1?'Chemistry Cycle':'Physics Cycle'})</h4><div className="table-wrap"><table><thead><tr><th>Code</th><th>Course Title</th><th>Credits</th><th>L–T–P</th></tr></thead><tbody>{[...(schemes.semesters?.[semNum]||schemes.semesters?.[String(semNum)]||[])].sort((a,b)=>b.credits-a.credits||a.syllabus_order-b.syllabus_order).map(row=><tr key={row.code}><td><b>{row.code}</b></td><td>{row.name}</td><td>{row.credits}</td><td>{row.ltp}</td></tr>)}<tr><td colSpan={2}><b>Total Credits</b></td><td><b>{(schemes.semesters?.[semNum]||schemes.semesters?.[String(semNum)]||[]).reduce((a,r)=>a+Number(r.credits||0),0)}</b></td><td></td></tr></tbody></table></div></div>)}</div></section>}</>}

    {/* ELECTIVES & DYNAMIC STUDENT GROUP ALLOCATION */}
    {loaded&&page==='electives'&&(()=>{
      const egDiv=divisions.find(d=>d.id===groupForm.division_id);
      const semDivs=divisions.filter(d=>String(d.semester)===String(groupForm.semester));
      const egSlots=slots.filter(s=>!s.is_break&&(groupForm.day!=='Saturday'||(s.is_saturday_valid&&s.id<6)));
      const egRange=daySlotRange(groupForm.day,'theory',groupForm.start_slot);
      const egCatalogCourses=courses.filter(c=>c.division_id===groupForm.division_id||['open_elective','department_elective'].includes(courseCategory(c)));
      const toggleSharedDiv=did=>{
        setGroupForm(g=>{
          const cur=new Set(g.shared_divisions||[]);
          if(cur.has(did)){if(did!==g.division_id)cur.delete(did)}else{cur.add(did)}
          return {...g,shared_divisions:[...cur]};
        });
      };
      const toggleBatchToken=tok=>{
        setGroupForm(g=>{
          const cur=new Set(g.student_allocations||[]);
          if(cur.has(tok))cur.delete(tok);else cur.add(tok);
          return {...g,student_allocations:[...cur]};
        });
      };
      return <><PageTitle eyebrow="ELECTIVE CATALOGUE & GROUP ALLOCATION" title="Open elective & student group management" sub="Create configurable elective groups per semester, assign student batches or individual student allocations, and prevent student schedule clashes across divisions."/>

      {/* Dynamic Elective Group Builder */}
      <section className="panel">
        <div className="panel-head">
          <div>
            <h3>{editingGroupId?'Edit Elective Group':'Create Dynamic Elective Group'}</h3>
            <p>Configure any number of Open or Department Elective groups per semester with dedicated student groups, faculty, room, day, and time.</p>
          </div>
          <span className="soft-tag">{electiveGroups.length} GROUP(S) SAVED</span>
        </div>
        <div className="form-grid four">
          <Field label="Elective Category">
            <select value={groupForm.elective_type} onChange={e=>setGroupForm({...groupForm,elective_type:e.target.value})}>
              <option value="open_elective">Open Elective</option>
              <option value="department_elective">Department / Professional Elective</option>
            </select>
          </Field>
          <Field label="Elective Group Name">
            <input placeholder="e.g. Open Elective Group 1" value={groupForm.group_name} onChange={e=>setGroupForm({...groupForm,group_name:e.target.value})}/>
          </Field>
          <Field label="Semester">
            <select value={groupForm.semester} onChange={e=>{
              const sem=e.target.value;
              const firstDiv=divisions.find(d=>String(d.semester)===sem);
              setGroupForm(g=>({...g,semester:sem,division_id:firstDiv?.id||'',shared_divisions:firstDiv?[firstDiv.id]:[],room_id:firstDiv?.default_room_id||g.room_id,student_allocations:[]}));
            }}>
              {SEMS.map(s=><option key={s} value={s}>Semester {semLabel(s)}</option>)}
            </select>
          </Field>
          <Field label="Primary Division">
            <select value={groupForm.division_id} onChange={e=>{
              const div=divisions.find(d=>d.id===e.target.value);
              setGroupForm(g=>({...g,division_id:e.target.value,shared_divisions:[...new Set([e.target.value,...(g.shared_divisions||[]).filter(id=>semDivs.some(sd=>sd.id===id))])],room_id:div?.default_room_id||g.room_id}));
            }}>
              {semDivs.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </Field>

          <Field label="Quick-pick Elective Subject (optional)">
            <select value={groupForm.course_id} onChange={e=>{
              const c=courses.find(x=>x.id===e.target.value);
              if(!c){setGroupForm(g=>({...g,course_id:''}));return}
              setGroupForm(g=>({...g,course_id:c.id,subject_code:c.code,subject_name:c.name,teacher_id:c.primary_teacher_id||g.teacher_id,credits:courseCredits(c)}));
            }}>
              <option value="">Type subject below or pick from catalog</option>
              {egCatalogCourses.map(c=><option key={c.id} value={c.id}>{c.code} · {c.name}</option>)}
            </select>
          </Field>
          <Field label="Elective Subject Code">
            <input placeholder="e.g. 22UCSO301" value={groupForm.subject_code} onChange={e=>setGroupForm({...groupForm,subject_code:e.target.value})}/>
          </Field>
          <Field label="Elective Subject Name">
            <input placeholder="e.g. Cloud Computing" value={groupForm.subject_name} onChange={e=>setGroupForm({...groupForm,subject_name:e.target.value})}/>
          </Field>
          <Field label="Student Group / Batch Label">
            <input placeholder="e.g. Group 1 / Batch A1" value={groupForm.student_group} onChange={e=>setGroupForm({...groupForm,student_group:e.target.value})}/>
          </Field>

          <Field label="Faculty Assigned">
            <select value={groupForm.teacher_id} onChange={e=>setGroupForm({...groupForm,teacher_id:e.target.value})}>
              <option value="">Choose faculty</option>
              {teachers.map(t=>{
                const busyWith=isTeacherBusyOn(t.id,groupForm.day,[Number(groupForm.start_slot)]);
                return <option key={t.id} value={t.id}>{t.name} · {dayFacultyLoad(t.id)}/{t.max_weekly_hours} hrs{busyWith?` [BUSY: ${busyWith}]`:''}</option>;
              })}
            </select>
          </Field>
          <Field label="Room Number (Active Classrooms)">
            <select value={groupForm.room_id} onChange={e=>setGroupForm({...groupForm,room_id:e.target.value})}>
              <option value="">Select room</option>
              {rooms.filter(r=>r.type!=='lab'&&r.active!==false).map(r=><option key={r.id} value={r.id}>{r.name} (Cap: {r.capacity})</option>)}
            </select>
          </Field>
          <Field label="Day">
            <select value={groupForm.day} onChange={e=>{
              const d=e.target.value;
              setGroupForm(g=>({...g,day:d,start_slot:(d==='Saturday'&&Number(g.start_slot)>=6)?'1':g.start_slot}));
            }}>
              {DAYS.map(d=><option key={d} value={d}>{d}</option>)}
            </select>
          </Field>
          <Field label="Start Time & End Time">
            <select value={groupForm.start_slot} onChange={e=>setGroupForm({...groupForm,start_slot:e.target.value})}>
              {egSlots.map(s=><option key={s.id} value={s.id}>{s.start_time} – {s.end_time}</option>)}
            </select>
          </Field>
        </div>

        {/* Cross-division participation, combined student count & exact student group allocation */}
        <div className="elective-alloc-box">
          <div>
            <b>Participating Divisions (Combined Cross-Division Elective Support — e.g., Div A + Div B)</b>
            <div className="chip-check-row">
              {semDivs.map(d=><label key={d.id} className="chip-check">
                <input type="checkbox" checked={(groupForm.shared_divisions||[]).includes(d.id)} onChange={()=>toggleSharedDiv(d.id)}/>
                <span>{d.name}</span>
              </label>)}
            </div>
          </div>
          {(groupForm.shared_divisions||[]).length>0&&(()=>{
            const activeShared=groupForm.shared_divisions||[];
            const totalComb=activeShared.reduce((s,id)=>s+Number(groupForm.division_counts?.[id]||0),0);
            const selRm=rooms.find(r=>r.id===groupForm.room_id);
            const capWarn=totalComb>0&&selRm&&selRm.capacity>0&&selRm.capacity<totalComb;
            return <div>
              <b>Registered Students per Division {totalComb>0&&<span className="combined-badge">Combined Total: {totalComb} students {activeShared.length>1?`(${activeShared.map(id=>`Div ${divisions.find(d=>d.id===id)?.section||id}`).join(' + ')})`:''}</span>}</b>
              <div className="form-grid four" style={{marginTop:6}}>
                {activeShared.map(did=>{
                  const dv=divisions.find(d=>d.id===did);
                  return <Field key={did} label={`${dv?.name||did} count`}><input type="number" min="0" placeholder="e.g. 28" value={groupForm.division_counts?.[did]??''} onChange={e=>setGroupForm(g=>({...g,division_counts:{...(g.division_counts||{}),[did]:e.target.value}}))}/></Field>;
                })}
              </div>
              {capWarn&&<div className="inline-clash-warn" style={{marginTop:8}}><ShieldAlert size={15}/><div><b>Room Capacity Insufficient:</b> Combined student count ({totalComb}) exceeds {selRm.name} capacity ({selRm.capacity}). Add or select a larger classroom in Advanced Administration.</div></div>}
            </div>;
          })()}
          <div>
            <b>Allocated Student Batches (optional batch-level split)</b>
            <div className="chip-check-row">
              {divisions.filter(d=>(groupForm.shared_divisions||[groupForm.division_id]).includes(d.id)).flatMap(d=>(d.batches||[]).map(b=>{
                const tok=`${d.id}:${b}`;
                return <label key={tok} className="chip-check">
                  <input type="checkbox" checked={(groupForm.student_allocations||[]).includes(tok)} onChange={()=>toggleBatchToken(tok)}/>
                  <span>{d.section}-{b}</span>
                </label>;
              }))}
            </div>
          </div>
          <Field label="Custom Student IDs / Group Tags (comma-separated, optional — e.g. 2SD24CS001, 2SD24CS002 or G1)">
            <input placeholder="e.g. 2SD24CS001, 2SD24CS002, G1" value={groupForm.custom_student_ids} onChange={e=>setGroupForm({...groupForm,custom_student_ids:e.target.value})}/>
          </Field>
        </div>

        <div className="day-form-actions">
          <button className="btn-primary" onClick={()=>saveDynamicElectiveGroup(true)} disabled={busy}>
            <Save size={15}/> {editingGroupId?'Update Elective Group':'Save Elective Group (Clash-Checked)'}
          </button>
          <button className="btn-outline" onClick={()=>saveDynamicElectiveGroup(false)} disabled={busy}>
            Save with Conflict Check Flag
          </button>
          {editingGroupId&&<button className="btn-outline" onClick={()=>{setEditingGroupId(null);setGroupForm(g=>({...g,group_name:'',course_id:'',subject_code:'',subject_name:'',student_allocations:[],custom_student_ids:''}))}}>Cancel Edit</button>}
          <span className="slot-preview-note">Timing: {egRange.start_time} – {egRange.end_time} · {egDiv?.name}</span>
        </div>
      </section>

      {validation.length>0&&<div className="validation-box"><b>Clash / Validation Alert:</b>{validation.map((p,i)=><p key={i}>• {p}</p>)}</div>}

      {/* Saved Dynamic Elective Groups Table */}
      <section className="panel mt-panel">
        <div className="panel-head">
          <div><h3>Configured Elective Groups ({electiveGroups.length})</h3><p>Each group keeps its own student allocation, faculty, room, day, and timing. Saving elective groups never deletes laboratory assignments.</p></div>
          <button className="btn-outline" onClick={refreshGlobalState}><RefreshCw size={15}/> Refresh</button>
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Sem / Divisions</th><th>Elective Group &amp; Type</th><th>Subject</th><th>Student Group &amp; Allocations</th><th>Faculty &amp; Room</th><th>Day &amp; Time</th><th>Actions</th></tr></thead>
            <tbody>
              {electiveGroups.map(g=><tr key={g.id}>
                <td><b>Sem {semLabel(g.semester)}</b><small className="subline">{(g.shared_divisions||[g.division_id]).map(did=>{const d=divisions.find(x=>x.id===did);return d?`Div ${d.section}`:did}).join(' + ')}{g.combined_student_count?` · ${g.combined_student_count} students`:''}</small></td>
                <td><b>{g.group_name}</b><small className="subline"><span className="type-pill">{g.elective_type==='open_elective'?'Open Elective':'Dept Elective'}</span>{(g.shared_divisions||[]).length>1&&<span className="combined-badge">Combined Session</span>}</small></td>
                <td><b>{g.subject_name}</b><small className="subline">{g.subject_code}</small></td>
                <td><b>{g.student_group}</b><small className="subline">{(g.student_allocations||[]).length?g.student_allocations.join(', '):'Group token: '+g.student_group}</small></td>
                <td><b>{g.teacher_name||teacherName(g.teacher_id)}</b><small className="subline">{g.room_name||g.room_id}</small></td>
                <td><b>{g.day||'—'}</b><small className="subline">{g.start_time&&g.end_time?`${g.start_time} – ${g.end_time}`:'Unscheduled'}</small></td>
                <td><div className="row-actions">
                  <button className="icon-btn" title="Edit elective group" onClick={()=>{
                    setEditingGroupId(g.id);
                    const batchTokens=new Set(divisions.flatMap(d=>(d.batches||[]).map(b=>`${d.id}:${b}`)));
                    const allocBatches=(g.student_allocations||[]).filter(t=>batchTokens.has(t));
                    const customToks=(g.student_allocations||[]).filter(t=>!batchTokens.has(t));
                    setGroupForm({
                      group_name:g.group_name||'',
                      elective_type:g.elective_type||'open_elective',
                      semester:String(g.semester||3),
                      division_id:g.division_id||'',
                      shared_divisions:g.shared_divisions||[g.division_id],
                      division_counts:g.division_counts||{},
                      course_id:g.course_id||'',
                      subject_code:g.subject_code||'',
                      subject_name:g.subject_name||'',
                      student_group:g.student_group||'',
                      student_allocations:allocBatches,
                      custom_student_ids:customToks.join(', '),
                      teacher_id:g.teacher_id||'',
                      room_id:g.room_id||'',
                      day:g.day||'Monday',
                      start_slot:String(g.start_slot||1),
                      credits:g.credits||3
                    });
                  }}><Pencil size={15}/></button>
                  <button className="icon-btn danger" title="Delete elective group" onClick={()=>deleteDynamicElectiveGroup(g.id)}><Trash2 size={15}/></button>
                </div></td>
              </tr>)}
              {!electiveGroups.length&&<tr><td colSpan={7}><div className="empty-inline">No dynamic elective groups created yet. Use the form above to add Open or Department Elective groups.</div></td></tr>}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel mt-panel"><div className="panel-head"><div><h3>Add open elective to course catalogue</h3><p>Quickly add an elective subject to the course catalogue.</p></div><span className="soft-tag">CATALOGUE</span></div>
      <div className="form-grid four"><Field label="Elective code"><input placeholder="OE501" value={newElective.code} onChange={e=>setNewElective({...newElective,code:e.target.value})}/></Field><Field label="Elective title"><input placeholder="Elective name" value={newElective.name} onChange={e=>setNewElective({...newElective,name:e.target.value})}/></Field><Field label="Semester / division"><select value={newElective.division_id} onChange={e=>setNewElective({...newElective,division_id:e.target.value})}>{divisions.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></Field><Field label="Faculty"><select value={newElective.primary_teacher_id} onChange={e=>setNewElective({...newElective,primary_teacher_id:e.target.value})}><option value="">Choose faculty</option>{teachers.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></Field></div>
      <button className="btn-primary mt" onClick={addElective}><Plus size={16}/> Add open elective</button></section>
      <section className="panel mt-panel"><div className="panel-head"><div><h3>Open &amp; Department Elective Courses</h3><p>Electives currently included in the course catalogue.</p></div></div>
      <div className="table-wrap"><table><thead><tr><th>Elective</th><th>Division</th><th>Faculty</th><th>Category</th><th>Group</th><th></th></tr></thead><tbody>{courses.filter(c=>c.elective_group||['open_elective','department_elective'].includes(courseCategory(c))).map(c=><tr key={c.id}><td><b>{c.name}</b><small className="subline">{c.code}</small></td><td>{divisionName(c.division_id)}</td><td>{teacherName(c.primary_teacher_id)}</td><td><span className="type-pill">{CATEGORY_LABELS[courseCategory(c)]||'Elective'}</span></td><td><code>{c.elective_group||'Dynamic'}</code></td><td><button className="icon-btn danger" onClick={()=>{const next=courses.filter(x=>x.id!==c.id);setData(d=>({...d,courses:next}));persistCourses(next)}}><Trash2 size={16}/></button></td></tr>)}</tbody></table>{!courses.some(c=>c.elective_group||['open_elective','department_elective'].includes(courseCategory(c)))&&<div className="empty-inline">No elective courses are currently configured.</div>}</div></section></>;
    })()}

    {/* ALLOCATION */}
    {loaded&&page==='allocation'&&(()=>{
      const currentDayRows=dayAssignments[activeDay]||[];
      const currentDiv=divisions.find(d=>d.id===dayForm.division_id);
      const isLabForm=dayForm.session_type==='lab';
      const isElecForm=dayForm.session_type==='open_elective'||dayForm.session_type==='department_elective';
      const divCourses=courses.filter(c=>c.division_id===dayForm.division_id&&(isLabForm?c.type==='lab':c.type!=='lab'));
      const labStartSlots=slots.filter(s=>!s.is_break&&[1,4,8].includes(s.id)&&!(activeDay==='Saturday'&&s.id>=6));
      const theoryStartSlots=slots.filter(s=>!s.is_break&&(activeDay!=='Saturday'||(s.is_saturday_valid&&s.id<6)));
      const computedRange=daySlotRange(activeDay,dayForm.session_type,dayForm.start_slot);
      const totalWeeklyRows=DAYS.reduce((n,d)=>n+(dayAssignments[d]||[]).length,0);
      const semDivs=divisions.filter(d=>String(d.semester)===String(dayForm.semester));
      const activeSlotIds=computedRange.slot_ids||[];
      const elecContext=isElecForm?{isElec:true,semester:dayForm.semester,subjectCode:dayForm.subject_code}:null;
      const add1Busy=isLabForm?isTeacherBusyOn(dayForm.additional_teacher_1_id,activeDay,activeSlotIds,editingId):null;
      const add2Busy=isLabForm?isTeacherBusyOn(dayForm.additional_teacher_2_id,activeDay,activeSlotIds,editingId):null;
      const primBusy=isTeacherBusyOn(dayForm.primary_teacher_id,activeDay,activeSlotIds,editingId,elecContext);
      const combinedMatch=(isElecForm&&!editingId)?findCombinedElectiveMatch(activeDay,activeSlotIds,dayForm.semester,dayForm.subject_code,dayForm.primary_teacher_id,null):null;
      const semElecGroups=(electiveGroups||[]).filter(eg=>Number(eg.semester)===Number(dayForm.semester));
      const dayScheduledElecGroups=(electiveGroups||[]).filter(eg=>eg.day===activeDay);
      const toggleDaySharedDiv=did=>{
        setDayForm(f=>{
          const cur=new Set(f.shared_divisions?.length?f.shared_divisions:[f.division_id]);
          if(cur.has(did)){if(cur.size>1)cur.delete(did)}else{cur.add(did)}
          const arr=[...cur];
          return {...f,division_id:arr.includes(f.division_id)?f.division_id:arr[0],shared_divisions:arr};
        });
      };
      const applyOpenElectiveGroupToDayForm=egId=>{
        const eg=semElecGroups.find(x=>x.id===egId);
        if(!eg) return;
        const sDivs=eg.shared_divisions?.length?eg.shared_divisions:[eg.division_id];
        setDayForm(f=>({
          ...f,
          session_type:eg.elective_type||'open_elective',
          division_id:eg.division_id||sDivs[0],
          shared_divisions:sDivs,
          division_counts:eg.division_counts||{},
          combined_group_id:eg.combined_group_id||eg.id||'',
          elective_group_name:eg.group_name||'',
          student_group:eg.student_group||eg.group_name||'',
          course_id:eg.course_id||'',
          subject_code:eg.subject_code||'',
          subject_name:eg.subject_name||'',
          primary_teacher_id:eg.teacher_id||f.primary_teacher_id,
          room_id:eg.room_id||f.room_id,
          start_slot:eg.start_slot?String(eg.start_slot):f.start_slot,
          custom_student_ids:(eg.student_allocations||[]).join(', ')
        }));
        flash(`Loaded combined group "${eg.group_name}" (${sDivs.map(id=>`Div ${divisions.find(d=>d.id===id)?.section||id}`).join(' + ')}).`);
      };
      return <>
      <PageTitle eyebrow="DAY-WISE TIMETABLE WORKSHOP" title="Separate day-wise timetable assignment" sub="Select a working day below to add, edit, and save independent assignments for Monday through Saturday. Switching days never clears other days."/>
      <div className="notice-panel"><AlertCircle size={18}/><div><b>Independent day-wise storage (Monday – Saturday) &amp; Global Clash Protection</b><p>Each day has its own assignment section and saved state. Global validation checks all semesters, divisions, 3-faculty labs, and elective student groups together before final generation.</p></div></div>

      {/* 6 Separate Day Tabs */}
      <div className="day-tabs-bar">
        {DAYS.map(d=>{
          const cnt=(dayAssignments[d]||[]).length;
          const isUnsaved=!!unsavedDays[d];
          const isSaved=!!dayStatus[d]?.saved&&!isUnsaved;
          return <button key={d} className={'day-tab-btn '+(activeDay===d?'active ':'')+(isSaved?'saved':isUnsaved?'unsaved':'')} onClick={()=>{setActiveDay(d);setEditingId(null);setValidation([]);if(d==='Saturday'&&Number(dayForm.start_slot)>=6){setDayForm(f=>({...f,start_slot:'1'}))}}}>
            <b>{d}</b>
            <div className="day-tab-meta">
              <span className="day-count-pill">{cnt} {cnt===1?'item':'items'}</span>
              <span className={'day-status-pill '+(isUnsaved?'unsaved':isSaved?'saved':'empty')}>{isUnsaved?'Unsaved':isSaved?'Saved':'Empty'}</span>
            </div>
          </button>;
        })}
      </div>

      {/* Active Day Assignment Section */}
      <section className="panel">
        <div className="panel-head">
          <div>
            <h3>{activeDay} Timetable Assignments</h3>
            <p>
              {unsavedDays[activeDay]
                ?'You have unsaved changes for '+activeDay+'. Click Save '+activeDay+' to persist.'
                :dayStatus[activeDay]?.saved_at
                  ?`Saved on ${dayStatus[activeDay].saved_at.replace('T',' ')} · ${currentDayRows.length} assignment(s)`
                  :'Add Regular Theory, 2-hour Laboratory, Open Elective, or Department Elective sessions for '+activeDay+'.'}
            </p>
          </div>
          <div className="day-head-actions">
            <span className={'day-status-badge '+(unsavedDays[activeDay]?'unsaved':dayStatus[activeDay]?.saved?'saved':'empty')}>
              {unsavedDays[activeDay]?'Unsaved changes':dayStatus[activeDay]?.saved?'Saved':'Not saved yet'}
            </span>
            <button className="btn-primary" onClick={()=>saveSingleDay(activeDay)} disabled={busy}>
              <Save size={15}/> {busy?'Saving…':`Save ${activeDay}`}
            </button>
          </div>
        </div>

        {/* Dynamic Assignment Form */}
        <div className="day-form-card">
          <div className="day-form-title"><b>{editingId?`Edit ${activeDay} Assignment`:`Add Assignment to ${activeDay}`}</b></div>
          <div className="form-grid four">
            <Field label="Semester">
              <select value={dayForm.semester} onChange={e=>{
                const sem=e.target.value;
                const firstDiv=divisions.find(d=>String(d.semester)===sem);
                setDayForm(f=>({...f,semester:sem,division_id:firstDiv?.id||'',shared_divisions:firstDiv?[firstDiv.id]:[],batch_name:f.session_type==='lab'?(firstDiv?.batches?.[0]||'A1'):'Full Class',room_id:f.session_type==='lab'?f.room_id:(firstDiv?.default_room_id||f.room_id),course_id:''}));
              }}>
                {SEMS.map(s=><option key={s} value={s}>Semester {semLabel(s)}</option>)}
              </select>
            </Field>
            <Field label={isElecForm&&(dayForm.shared_divisions||[]).length>1?`Primary Division (Combined: ${(dayForm.shared_divisions||[]).map(id=>`Div ${divisions.find(d=>d.id===id)?.section||id}`).join(' + ')})`:'Division'}>
              <select value={dayForm.division_id} onChange={e=>{
                const div=divisions.find(d=>d.id===e.target.value);
                setDayForm(f=>({...f,division_id:e.target.value,shared_divisions:f.session_type==='open_elective'||f.session_type==='department_elective'?[...new Set([e.target.value,...(f.shared_divisions||[]).filter(id=>semDivs.some(sd=>sd.id===id))])]:[e.target.value],batch_name:f.session_type==='lab'?(div?.batches?.[0]||'A1'):(f.session_type==='theory'?'Full Class':f.student_group),room_id:f.session_type==='lab'?f.room_id:(div?.default_room_id||f.room_id),course_id:''}));
              }}>
                {semDivs.map(d=><option key={d.id} value={d.id}>{d.name} · Div {d.section}</option>)}
              </select>
            </Field>
            <Field label="Subject Category / Session Type">
              <select value={dayForm.session_type} onChange={e=>{
                const st=e.target.value;
                const firstLabRoom=rooms.find(r=>r.type==='lab')?.id||'';
                setDayForm(f=>({
                  ...f,session_type:st,course_id:'',
                  batch_name:st==='lab'?(currentDiv?.batches?.[0]||'A1'):(st==='theory'?'Full Class':f.student_group),
                  room_id:st==='lab'?firstLabRoom:(currentDiv?.default_room_id||''),
                  start_slot:'1',
                  additional_teacher_1_id:st==='lab'?f.additional_teacher_1_id:'',
                  additional_teacher_2_id:st==='lab'?f.additional_teacher_2_id:''
                }));
              }}>
                <option value="theory">Regular Theory (1 hr)</option>
                <option value="lab">Laboratory (2 continuous hrs)</option>
                <option value="open_elective">Open Elective (1 hr)</option>
                <option value="department_elective">Department / Professional Elective (1 hr)</option>
              </select>
            </Field>
            {isLabForm
              ?<Field label="Batch (Laboratory)">
                <select value={dayForm.batch_name} onChange={e=>setDayForm(f=>({...f,batch_name:e.target.value}))}>
                  <option value="ALL">ALL (Entire Division)</option>
                  {(currentDiv?.batches||['A1','A2','A3']).map(b=><option key={b} value={b}>Batch {b}</option>)}
                </select>
              </Field>
              :isElecForm
                ?<Field label="Elective Student Group / Batch">
                  <input placeholder="e.g. Group 1 or A1" value={dayForm.student_group} onChange={e=>setDayForm(f=>({...f,student_group:e.target.value}))}/>
                </Field>
                :<Field label="Batch (Theory)">
                  <select value="Full Class" disabled><option value="Full Class">Full Class (Theory)</option></select>
                </Field>
            }

            <Field label="Quick-pick catalog subject (optional)">
              <select value={dayForm.course_id} onChange={e=>handleCoursePick(e.target.value)}>
                <option value="">Select existing subject or type below</option>
                {divCourses.map(c=><option key={c.id} value={c.id}>{c.code} – {c.name}</option>)}
              </select>
            </Field>
            <Field label="Subject name">
              <input placeholder="e.g. Operating Systems" value={dayForm.subject_name} onChange={e=>setDayForm(f=>({...f,subject_name:e.target.value}))}/>
            </Field>
            <Field label="Subject code">
              <input placeholder="e.g. 22UCSC501" value={dayForm.subject_code} onChange={e=>setDayForm(f=>({...f,subject_code:e.target.value}))}/>
            </Field>
            <Field label="Room / Laboratory number">
              <select value={dayForm.room_id} onChange={e=>setDayForm(f=>({...f,room_id:e.target.value}))}>
                <option value="">Select {isLabForm?'active laboratory':'active classroom'}</option>
                {rooms.filter(r=>r.active!==false&&(isLabForm?r.type==='lab':r.type!=='lab')).map(r=><option key={r.id} value={r.id}>{r.name} (Cap: {r.capacity})</option>)}
              </select>
            </Field>

            <Field label={`Faculty name (Course Instructor)${isLabForm&&((dayForm.subject_code||'').toUpperCase().includes('CHEM')||(dayForm.subject_name||'').toUpperCase().includes('CHEMISTRY'))?' — Chemistry Only':''}`}>
              <select value={dayForm.primary_teacher_id} onChange={e=>setDayForm(f=>({...f,primary_teacher_id:e.target.value}))}>
                <option value="">Choose Course Instructor</option>
                {teachers.filter(t=>!(isLabForm&&((dayForm.subject_code||'').toUpperCase().includes('CHEM')||(dayForm.subject_name||'').toUpperCase().includes('CHEMISTRY'))&&String(t.department||'').toLowerCase()!=='chemistry')).map(t=>{
                  const busyNote=isTeacherBusyOn(t.id,activeDay,activeSlotIds,editingId,elecContext);
                  return <option key={t.id} value={t.id}>{t.name} ({t.department}) · {dayFacultyLoad(t.id)}/{t.max_weekly_hours} hrs{busyNote?` [BUSY: ${busyNote}]`:''}</option>;
                })}
              </select>
            </Field>
            {isLabForm&&(()=>{
              const recAv=dayLabRecs?.all_eligible_available||[];
              const recUnav=dayLabRecs?.unavailable_or_ineligible||[];
              return <>
                <Field label="Additional Faculty 1 (AI Priority Ranked)">
                  <select value={dayForm.additional_teacher_1_id} onChange={e=>setDayForm(f=>({...f,additional_teacher_1_id:e.target.value}))}>
                    <option value="">Choose AI-recommended / eligible faculty 1</option>
                    {recAv.length>0
                      ?recAv.filter(t=>t.teacher_id!==dayForm.additional_teacher_2_id).map(t=><option key={t.teacher_id} value={t.teacher_id}>{t.priority_label?`[${t.priority_label}] `:''}{t.faculty} ({t.department}) · {t.current_hours}/{t.max_weekly_hours} hrs</option>)
                      :teachers.filter(t=>t.id!==dayForm.primary_teacher_id&&t.id!==dayForm.additional_teacher_2_id).sort((a,b)=>dayFacultyLoad(a.id)-dayFacultyLoad(b.id)||a.name.localeCompare(b.name)).map(t=>{
                        const busyNote=isTeacherBusyOn(t.id,activeDay,activeSlotIds,editingId);
                        return <option key={t.id} value={t.id} disabled={Boolean(busyNote)}>{t.name} · {dayFacultyLoad(t.id)}/{t.max_weekly_hours} hrs{busyNote?` [CLASH: ${busyNote}]`:' (Available)'}</option>;
                      })
                    }
                    {recUnav.length>0&&<optgroup label="Unavailable / Ineligible (Cannot assign)">{recUnav.map(t=><option key={t.teacher_id} value={t.teacher_id} disabled>{t.faculty} — {t.unavailable_reason}</option>)}</optgroup>}
                  </select>
                </Field>
                <Field label="Additional Faculty 2 (AI Priority Ranked)">
                  <select value={dayForm.additional_teacher_2_id} onChange={e=>setDayForm(f=>({...f,additional_teacher_2_id:e.target.value}))}>
                    <option value="">Choose AI-recommended / eligible faculty 2</option>
                    {recAv.length>0
                      ?recAv.filter(t=>t.teacher_id!==dayForm.additional_teacher_1_id).map(t=><option key={t.teacher_id} value={t.teacher_id}>{t.priority_label?`[${t.priority_label}] `:''}{t.faculty} ({t.department}) · {t.current_hours}/{t.max_weekly_hours} hrs</option>)
                      :teachers.filter(t=>t.id!==dayForm.primary_teacher_id&&t.id!==dayForm.additional_teacher_1_id).sort((a,b)=>dayFacultyLoad(a.id)-dayFacultyLoad(b.id)||a.name.localeCompare(b.name)).map(t=>{
                        const busyNote=isTeacherBusyOn(t.id,activeDay,activeSlotIds,editingId);
                        return <option key={t.id} value={t.id} disabled={Boolean(busyNote)}>{t.name} · {dayFacultyLoad(t.id)}/{t.max_weekly_hours} hrs{busyNote?` [CLASH: ${busyNote}]`:' (Available)'}</option>;
                      })
                    }
                    {recUnav.length>0&&<optgroup label="Unavailable / Ineligible (Cannot assign)">{recUnav.map(t=><option key={t.teacher_id} value={t.teacher_id} disabled>{t.faculty} — {t.unavailable_reason}</option>)}</optgroup>}
                  </select>
                </Field>
              </>;
            })()}

            {isElecForm&&<>
              <Field label="Elective Group Name">
                <input placeholder="e.g. Open Elective Group 1" value={dayForm.elective_group_name} onChange={e=>setDayForm(f=>({...f,elective_group_name:e.target.value}))}/>
              </Field>
              <Field label="Student Allocations (comma-separated IDs/batches)">
                <input placeholder="e.g. SEM3_DIV_A:A1, 2SD24CS001" value={dayForm.custom_student_ids} onChange={e=>setDayForm(f=>({...f,custom_student_ids:e.target.value}))}/>
              </Field>
            </>}

            <Field label={isLabForm?'Start time (2-hr lab slot)':'Start time'}>
              <select value={dayForm.start_slot} onChange={e=>setDayForm(f=>({...f,start_slot:e.target.value}))}>
                {isLabForm
                  ?labStartSlots.map(s=><option key={s.id} value={s.id}>{s.start_time}</option>)
                  :theoryStartSlots.map(s=><option key={s.id} value={s.id}>{s.start_time}</option>)
                }
              </select>
            </Field>
            <Field label={isLabForm?'End time (auto +2 hrs)':'End time (auto +1 hr)'}>
              <input value={computedRange.end_time||'—'} readOnly className="readonly-input"/>
            </Field>
          </div>

          {/* Combined Division Support directly in Day-wise Elective Form */}
          {isElecForm&&(()=>{
            const activeShared=dayForm.shared_divisions?.length?dayForm.shared_divisions:[dayForm.division_id];
            const totalComb=activeShared.reduce((s,id)=>s+Number(dayForm.division_counts?.[id]||0),0);
            const selRm=rooms.find(r=>r.id===dayForm.room_id);
            const capWarn=totalComb>0&&selRm&&selRm.capacity>0&&selRm.capacity<totalComb;
            return <div className="elective-alloc-box" style={{marginTop:12}}>
              {semElecGroups.length>0&&<Field label="Load Saved Group from Open Electives (auto-recognizes participating divisions)">
                <select value="" onChange={e=>{if(e.target.value)applyOpenElectiveGroupToDayForm(e.target.value)}}>
                  <option value="">Select a saved Sem {semLabel(Number(dayForm.semester))} elective group ({semElecGroups.length} available)…</option>
                  {semElecGroups.map(eg=><option key={eg.id} value={eg.id}>{eg.group_name} · {eg.subject_code} {eg.subject_name} ({(eg.shared_divisions||[eg.division_id]).map(id=>`Div ${divisions.find(d=>d.id===id)?.section||id}`).join(' + ')}{eg.combined_student_count?` · ${eg.combined_student_count} students`:''})</option>)}
                </select>
              </Field>}
              <div>
                <b>Participating Divisions (Combine Div A + Div B into ONE shared elective assignment)</b>
                <div className="chip-check-row">
                  {semDivs.map(d=><label key={d.id} className="chip-check">
                    <input type="checkbox" checked={activeShared.includes(d.id)} onChange={()=>toggleDaySharedDiv(d.id)}/>
                    <span>{d.name}</span>
                  </label>)}
                </div>
              </div>
              <div>
                <b>Registered Students per Division {totalComb>0&&<span className="combined-badge">Combined Total: {totalComb} students ({activeShared.map(id=>`Div ${divisions.find(d=>d.id===id)?.section||id}`).join(' + ')})</span>}</b>
                <div className="form-grid four" style={{marginTop:6}}>
                  {activeShared.map(did=>{
                    const dv=divisions.find(d=>d.id===did);
                    return <Field key={did} label={`${dv?.name||did} student count`}><input type="number" min="0" placeholder="e.g. 25" value={dayForm.division_counts?.[did]??''} onChange={e=>setDayForm(f=>({...f,division_counts:{...(f.division_counts||{}),[did]:e.target.value}}))}/></Field>;
                  })}
                </div>
                {capWarn&&<div className="inline-clash-warn" style={{marginTop:8}}><ShieldAlert size={15}/><div><b>Room Capacity Exceeded:</b> Combined student count ({totalComb}) exceeds {selRm.name} capacity ({selRm.capacity}). Select a larger classroom.</div></div>}
              </div>
            </div>;
          })()}

          {/* Smart Combined Elective Match Banner vs Genuine Faculty Clash Warning */}
          {combinedMatch&&!primBusy&&<div className="form-note" style={{background:'#e9f4ec',border:'1px solid #b6d9be',color:'#21532d',marginTop:12}}>
            <b><CheckCircle2 size={15} style={{verticalAlign:'middle',marginRight:6}}/>Combined Elective Session Detected ({activeDay} · {computedRange.start_time}–{computedRange.end_time}):</b> {combinedMatch.division_name||combinedMatch.division_id} already has <b>{combinedMatch.subject_code} ({combinedMatch.subject_name})</b> with <b>{teacherName(dayForm.primary_teacher_id)}</b>. Clicking <b>Add Assignment</b> will combine all selected divisions into <b>ONE shared timetable entry</b> (1 faculty, 1 classroom) without creating a duplicate or false faculty clash.
          </div>}

          {/* AI Priority 1 & Priority 2 Additional Lab Faculty Cards */}
          {isLabForm&&dayLabRecs&&<div className="ai-rec-panel">
            <div className="ai-rec-header">
              <b><Sparkles size={15}/> AI Recommended Additional Lab Faculty ({activeDay} · {computedRange.start_time}–{computedRange.end_time})</b>
              {dayLabRecs.recommended_priority_1&&dayLabRecs.recommended_priority_2&&<button type="button" className="btn-outline mini-btn" onClick={()=>{
                setDayForm(f=>({...f,additional_teacher_1_id:dayLabRecs.recommended_priority_1.teacher_id,additional_teacher_2_id:dayLabRecs.recommended_priority_2.teacher_id}));
                flash(`Selected ${dayLabRecs.recommended_priority_1.faculty} (Priority 1) and ${dayLabRecs.recommended_priority_2.faculty} (Priority 2).`);
              }}>Auto-fill Priority 1 &amp; 2</button>}
            </div>
            {(dayLabRecs.recommended_priority_1||dayLabRecs.recommended_priority_2)?<div className="ai-rec-grid">
              {[dayLabRecs.recommended_priority_1,dayLabRecs.recommended_priority_2].filter(Boolean).map((rec,idx)=><div key={rec.teacher_id} className={`ai-rec-card ${idx===0?'p1':'p2'}`}>
                <div className="ai-rec-top">
                  <span className="ai-badge">{rec.priority_label}</span>
                  <button type="button" className="btn-outline mini-btn" onClick={()=>setDayForm(f=>idx===0?{...f,additional_teacher_1_id:rec.teacher_id}:{...f,additional_teacher_2_id:rec.teacher_id})}>Use as Addl {idx+1}</button>
                </div>
                <b>{rec.faculty} <small>({rec.department} · {rec.current_hours}/{rec.max_weekly_hours} hrs/wk)</small></b>
                <ul>{(rec.reasons||[]).map((r,ri)=><li key={ri}>{r}</li>)}</ul>
              </div>)}
            </div>:<div className="inline-clash-warn"><ShieldAlert size={16}/><div><b>{dayLabRecs.message}</b></div></div>}
            {(dayLabRecs.history_status?.missing_historical_data||[]).map((n,ni)=><div key={ni} className="subline" style={{marginTop:6}}>{n}</div>)}
          </div>}

          {/* Real-time clash feedback for selected faculty before saving */}
          {(primBusy||add1Busy||add2Busy)&&<div className="inline-clash-warn">
            <ShieldAlert size={16}/>
            <div>
              <b>Live Faculty Availability Warning ({activeDay} · {computedRange.start_time}–{computedRange.end_time}):</b>
              {primBusy&&<span> Course Instructor {teacherName(dayForm.primary_teacher_id)} is already teaching {primBusy}.</span>}
              {add1Busy&&<span> Additional Faculty 1 {teacherName(dayForm.additional_teacher_1_id)} clashes with {add1Busy}.</span>}
              {add2Busy&&<span> Additional Faculty 2 {teacherName(dayForm.additional_teacher_2_id)} clashes with {add2Busy}.</span>}
              {isLabForm&&labSuggestions.length>0&&<div className="suggest-line">
                <span>Available workload-ranked alternatives: {labSuggestions.slice(0,3).map(s=>`${s.faculty} (${s.current_hours} hrs)`).join(', ')}</span>
                <button type="button" className="btn-outline mini-btn" onClick={()=>{
                  const avail=labSuggestions.filter(s=>s.teacher_id!==dayForm.primary_teacher_id);
                  setDayForm(f=>({...f,additional_teacher_1_id:avail[0]?.teacher_id||'',additional_teacher_2_id:avail[1]?.teacher_id||''}));
                }}>Auto-select lowest-load available faculty</button>
              </div>}
            </div>
          </div>}

          {/* Strict 3-faculty availability check when fewer than 3 eligible faculty exist for full 2-hr lab slot */}
          {isLabForm&&labTeamStatus&&!labTeamStatus.valid&&<div className="inline-clash-warn">
            <ShieldAlert size={16}/>
            <div>
              <b>{labTeamStatus.message}</b>
              {(labTeamStatus.alternative_slots||[]).length>0&&<div className="suggest-line">
                <span>Available 2-hr alternatives:</span>
                {labTeamStatus.alternative_slots.map((alt,i)=><button type="button" key={i} className="btn-outline mini-btn" onClick={()=>{
                  setActiveDay(alt.day);
                  setDayForm(f=>({...f,start_slot:String(alt.start_slot),primary_teacher_id:alt.recommended_team?.[0]?.teacher_id||f.primary_teacher_id,additional_teacher_1_id:alt.recommended_team?.[1]?.teacher_id||'',additional_teacher_2_id:alt.recommended_team?.[2]?.teacher_id||''}));
                }}>{alt.day} · {alt.time_range}</button>)}
              </div>}
            </div>
          </div>}

          <div className="day-form-actions">
            <button className="btn-primary" onClick={()=>addOrUpdateDayItem(false)} type="button">
              {editingId?<><CheckCircle2 size={16}/> Update Assignment</>:<><Plus size={16}/> Add Assignment</>}
            </button>
            {isLabForm&&labTeamStatus?.valid&&labTeamStatus.faculty_team?.length>=3&&<button className="btn-outline" type="button" onClick={()=>{
              setDayForm(f=>({...f,primary_teacher_id:labTeamStatus.faculty_team[0].teacher_id,additional_teacher_1_id:labTeamStatus.faculty_team[1].teacher_id,additional_teacher_2_id:labTeamStatus.faculty_team[2].teacher_id}));
              flash('Auto-selected 3 eligible, available faculty ranked by workload.');
            }}>
              <Wand2 size={15}/> Auto-select Valid Lab Team
            </button>}
            {editingId&&<button className="btn-outline" type="button" onClick={()=>{setEditingId(null);setDayForm(f=>({...f,course_id:'',subject_name:'',subject_code:'',elective_group_name:'',custom_student_ids:''}))}}>Cancel Edit</button>}
            <span className="slot-preview-note">
              {isLabForm
                ?(activeDay==='Saturday'?'Saturday labs: 8:00 AM – 10:00 AM or 10:30 AM – 12:30 PM only':'2-hour lab slots: 8:00–10:00 AM, 10:30 AM–12:30 PM, 2:30–4:30 PM')
                :`Selected period: ${computedRange.start_time} – ${computedRange.end_time}`}
            </span>
          </div>
        </div>

        {/* Dynamic Assignment Rows for Active Day */}
        <div className="table-wrap mt-panel">
          <table className="allocation-table">
            <thead>
              <tr>
                <th>Sem / Div / Group</th>
                <th>Subject</th>
                <th>Category &amp; Timing</th>
                <th>Faculty Assignment</th>
                <th>Room / Lab</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {currentDayRows.length===0&&<tr><td colSpan={6}><div className="empty-inline">No assignments added for {activeDay} yet. Use the form above and click <b>Add Assignment</b>.</div></td></tr>}
              {currentDayRows.map(item=>{
                const sDivs=item.shared_divisions?.length?item.shared_divisions:[item.division_id];
                const isCombined=sDivs.length>1;
                const divTitle=isCombined?`Sem ${semLabel(item.semester)} · ${sDivs.map(id=>`Div ${divisions.find(d=>d.id===id)?.section||id}`).join(' + ')}`:`Sem ${semLabel(item.semester)} · ${item.division_name||item.division_id}`;
                return <tr key={item.id} className={editingId===item.id?'editing-row':''}>
                <td>
                  <b>{divTitle}</b>
                  {isCombined&&<span className="combined-badge">Combined Session{item.combined_student_count?` · ${item.combined_student_count} students`:''}</span>}
                  <small className="subline">{item.session_type==='lab'?`Batch ${item.batch_name}`:(item.student_group||item.batch_name||'Full Class')}</small>
                  {(item.student_allocations||[]).length>0&&<small className="subline">Students: {item.student_allocations.join(', ')}</small>}
                </td>
                <td>
                  <b>{item.subject_name}</b>
                  <small className="subline">{item.subject_code} · <span className="credit-badge">{item.session_type==='lab'?1:(item.credits||3)} cr</span></small>
                </td>
                <td>
                  <span className="type-pill">{CATEGORY_LABELS[item.session_type]||'Theory'}</span>
                  <small className="subline"><b>{item.start_time} – {item.end_time}</b></small>
                  {item.session_type==='lab'&&<small className="subline lab-note">2 continuous hrs</small>}
                  {item.elective_group_name&&<small className="subline">{item.elective_group_name}</small>}
                </td>
                <td>
                  <b>{item.primary_teacher_name||teacherName(item.primary_teacher_id)}</b>
                </td>
                <td>{item.room_name||item.room_id}</td>
                <td>
                  <div className="row-actions">
                    <button className="icon-btn" title="Edit assignment" onClick={()=>editDayItem(item)}><Pencil size={15}/></button>
                    <button className="icon-btn danger" title="Delete assignment" onClick={()=>deleteDayItem(activeDay,item.id)}><Trash2 size={15}/></button>
                  </div>
                </td>
              </tr>})}
            </tbody>
          </table>
        </div>

        {dayScheduledElecGroups.length>0&&<div className="mt-panel" style={{paddingTop:14,borderTop:'1px solid #e5e9e0'}}>
          <div className="panel-head" style={{marginBottom:10}}><div><h4 style={{margin:0}}>Scheduled Combined / Open Elective Groups on {activeDay}</h4><p className="subline">Managed from Open Electives — stored as one shared entry across all participating divisions.</p></div></div>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Sem / Participating Divisions</th><th>Elective Group</th><th>Subject</th><th>Faculty &amp; Room</th><th>Time</th><th>Actions</th></tr></thead>
              <tbody>
                {dayScheduledElecGroups.map(eg=><tr key={eg.id}>
                  <td><b>Sem {semLabel(eg.semester)} · {(eg.shared_divisions||[eg.division_id]).map(id=>`Div ${divisions.find(d=>d.id===id)?.section||id}`).join(' + ')}</b>{(eg.shared_divisions||[]).length>1&&<span className="combined-badge">Combined Session{eg.combined_student_count?` · ${eg.combined_student_count} students`:''}</span>}</td>
                  <td><b>{eg.group_name}</b><small className="subline">{eg.student_group}</small></td>
                  <td><b>{eg.subject_name}</b><small className="subline">{eg.subject_code}</small></td>
                  <td><b>{eg.teacher_name||teacherName(eg.teacher_id)}</b><small className="subline">{eg.room_name||eg.room_id}</small></td>
                  <td><b>{eg.start_time} – {eg.end_time}</b></td>
                  <td><div className="row-actions">
                    <button className="icon-btn" title="Edit in Open Electives" onClick={()=>{setPage('electives');setEditingGroupId(eg.id);const batchTokens=new Set(divisions.flatMap(d=>(d.batches||[]).map(b=>`${d.id}:${b}`)));setGroupForm({group_name:eg.group_name||'',elective_type:eg.elective_type||'open_elective',semester:String(eg.semester||3),division_id:eg.division_id||'',shared_divisions:eg.shared_divisions||[eg.division_id],division_counts:eg.division_counts||{},course_id:eg.course_id||'',subject_code:eg.subject_code||'',subject_name:eg.subject_name||'',student_group:eg.student_group||'',student_allocations:(eg.student_allocations||[]).filter(t=>batchTokens.has(t)),custom_student_ids:(eg.student_allocations||[]).filter(t=>!batchTokens.has(t)).join(', '),teacher_id:eg.teacher_id||'',room_id:eg.room_id||'',day:eg.day||'Monday',start_slot:String(eg.start_slot||1),credits:eg.credits||3});}}><Pencil size={15}/></button>
                    <button className="icon-btn danger" title="Delete elective group across all divisions" onClick={()=>deleteDynamicElectiveGroup(eg.id)}><Trash2 size={15}/></button>
                  </div></td>
                </tr>)}
              </tbody>
            </table>
          </div>
        </div>}
      </section>

      {validation.length>0&&<div className="validation-box"><b>Unresolved Errors / Clashes ({validation.length}):</b>{validation.map((p,i)=><p key={i}>• {p}</p>)}</div>}

      {/* Complete Weekly Save & Generate Bar */}
      <div className="generate-bar weekly-bar">
        <div>
          <b>Weekly Timetable Status ({totalWeeklyRows} day-wise + {electiveGroups.length} elective group assignments across Mon–Sat)</b>
          <div className="weekly-status-strip">
            {DAYS.map(d=><span key={d} className={'mini-day-chip '+(unsavedDays[d]?'unsaved':dayStatus[d]?.saved?'saved':'empty')}>{d.slice(0,3)}: {(dayAssignments[d]||[]).length} {unsavedDays[d]?'(Unsaved)':dayStatus[d]?.saved?'(Saved)':''}</span>)}
          </div>
        </div>
        <div className="weekly-actions">
          <button className="btn-outline large" onClick={saveAllDays} disabled={busy}>{busy?'Saving…':<><Save size={16}/> Save Complete Weekly Timetable</>}</button>
          <button className="btn-outline large" onClick={runAiClashResolution} disabled={busy}><Wand2 size={16}/> AI Clash Audit &amp; Resolve</button>
          <button className="btn-outline large" onClick={()=>generate(dayForm.semester)} disabled={busy}><RefreshCw size={15}/> Regenerate Sem {semLabel(Number(dayForm.semester))}</button>
          <button className="btn-primary large" onClick={()=>generate(null)} disabled={busy}>{busy?<RefreshCw className="spin" size={17}/>:<Sparkles size={17}/>} Generate Timetable</button>
        </div>
      </div>

      {/* Agentic AI Global Clash Detection & Resolution Panel */}
      <section className="panel mt-panel">
        <div className="panel-head">
          <div>
            <h3><ShieldAlert size={17}/> Global Clash Detection &amp; Agentic AI Resolution</h3>
            <p>Reads all saved assignments across every semester, division, 3-faculty laboratory, and elective group. Proposes workload-balanced verified corrections for your approval without auto-overwriting.</p>
          </div>
          <button className="btn-primary" onClick={runAiClashResolution} disabled={busy}><Wand2 size={15}/> Run AI Clash Resolution</button>
        </div>

        {globalAnalysis&&<>
          <div className="stats-grid compact">
            <Stat icon={globalAnalysis.valid?CheckCircle2:ShieldAlert} label="Global Status" value={globalAnalysis.valid?'VALID · 0 Clashes':`${globalAnalysis.hard_clash_count} Hard Clash(es)`} tone={globalAnalysis.valid?'sage':'peach'}/>
            <Stat icon={Users} label="Faculty Clashes" value={globalAnalysis.summary?.faculty_clashes??0} tone="cream"/>
            <Stat icon={GraduationCap} label="Elective / Student Clashes" value={globalAnalysis.summary?.elective_student_clashes??0} tone="lavender"/>
            <Stat icon={Building2} label="Room / Batch Clashes" value={(globalAnalysis.summary?.room_clashes??0)+(globalAnalysis.summary?.batch_clashes??0)} tone="sage"/>
          </div>

          {(globalAnalysis.agent_reasoning_log||[]).length>0&&<div className="form-note">
            <b>AI Agent Audit Trace:</b>
            {globalAnalysis.agent_reasoning_log.map((line,i)=><div key={i}>• {line}</div>)}
          </div>}

          {(globalAnalysis.clashes||[]).length>0&&<div className="ai-clash-list">
            {globalAnalysis.clashes.map(c=><div className="ai-clash-card" key={c.id}>
              <div className="ai-clash-head">
                <b>{c.title}</b>
                <span className="clash-badge">{c.clash_type} · {c.day} {c.time_range}</span>
              </div>
              <p>{c.description}</p>
              {(c.existing_assignment||c.conflicting_assignment||c.new_conflicting_assignment)&&<div className="ai-involved">
                {c.existing_assignment&&<div className="ai-rec-chip"><b>Existing assignment</b><small>{typeof c.existing_assignment==='string'?c.existing_assignment:`${c.existing_assignment.division_name||c.existing_assignment.division_id} · ${c.existing_assignment.subject_code} (${c.existing_assignment.subject_name}) · ${c.existing_assignment.day} ${c.existing_assignment.time_range} · ${c.existing_assignment.room_name}`}</small></div>}
                {(c.conflicting_assignment||c.new_conflicting_assignment)&&(()=>{const cf=c.conflicting_assignment||c.new_conflicting_assignment;return <div className="ai-rec-chip"><b>Conflicting assignment</b><small>{typeof cf==='string'?cf:`${cf.division_name||cf.division_id} · ${cf.subject_code} (${cf.subject_name}) · ${cf.day} ${cf.time_range} · ${cf.room_name}`}</small></div>;})()}
              </div>}
              <div className="ai-involved">
                {(c.involved_records||[]).map(rec=><div className="ai-rec-chip" key={rec.uid}>
                  <b>{rec.division_name} · {rec.subject_code} ({rec.subject_name})</b>
                  <small>{rec.day} {rec.time_range} · {rec.room_name} · Batch/Group: {rec.batch_name}</small>
                  <small>Faculty: {[rec.primary_teacher_name,...(rec.secondary_teacher_names||[])].filter(Boolean).join(', ')}</small>
                </div>)}
              </div>
              {(c.proposals||[]).length>0
                ?<div className="ai-proposals">
                  <small><b>AI-Recommended Corrections (counterfactual-verified, click Approve &amp; Apply):</b></small>
                  {c.proposals.map(p=><div className="ai-proposal-row" key={p.proposal_id}>
                    <div>
                      <b>{p.title}</b>
                      <small className="subline">{p.reason} · Clashes: {p.clashes_before} → {p.clashes_after} {p.verified_clean?'(Resolves completely)':''}</small>
                    </div>
                    <button className="btn-primary mini-btn" onClick={()=>approveResolutionProposal(p.target_uid,p.patch)} disabled={busy}>Approve &amp; Apply</button>
                  </div>)}
                </div>
                :<div className="subline">No automatic single-step swap found; manually adjust one of the conflicting assignments above.</div>
              }
            </div>)}
          </div>}

          {(globalAnalysis.soft_warnings||[]).length>0&&<div className="form-note" style={{marginTop:12}}>
            <b>Soft Constraint Warnings ({globalAnalysis.soft_warnings.length} — Informational Only, Does Not Block Generation):</b>
            {globalAnalysis.soft_warnings.map((sw,si)=><div key={si}>• <b>{sw.title}:</b> {sw.description}</div>)}
          </div>}
          {(globalAnalysis.recommendations||[]).length>0&&<div className="form-note" style={{marginTop:8,background:'#eef5f9',color:'#275470'}}>
            <b>Optional Scheduling Recommendations:</b>
            {globalAnalysis.recommendations.map((rec,ri)=><div key={ri}>• {rec}</div>)}
          </div>}
        </>}
      </section>

      <div className="panel resource-panel mt-panel"><div className="panel-head"><div><h3>Global timetable settings</h3><p>Shared timing, days, rooms and faculty constraints from the backend dataset.</p></div></div>
      <div className="resource-grid"><div><h4><Clock3 size={16}/> Period structure</h4>{slots.map(s=><div className="resource-row" key={s.id}><span>{s.label||'Period '+s.id}</span><b>{s.start_time} – {s.end_time}{s.is_break?' (BREAK)':''}</b></div>)}</div><div><h4><Building2 size={16}/> Rooms &amp; laboratories</h4>{rooms.map(r=><div className="resource-row" key={r.id}><span>{r.name}</span><b>{r.type}</b></div>)}</div></div></div>
      </>;
    })()}

    {/* ADVANCED ADMIN */}
    {loaded&&page==='advanced'&&<AdvancedAdmin teachers={teachers} rooms={rooms} slots={slots} days={DAYS} divisions={divisions} courses={courses} onRefreshData={refreshSdData}/>}

    {/* GENERATED TIMETABLES */}
    {loaded&&page==='generated'&&<><PageTitle eyebrow="PUBLISHED TIMETABLES" title="Generated timetable collection" sub="View the combined solver result by semester division or faculty member."/>
    {result?<><div className="stats-grid no-print"><Stat icon={CalendarDays} label="Classes scheduled" value={result.stats?.total_classes_scheduled??result.schedule?.length??0} tone="sage"/><Stat icon={Clock3} label="Hours scheduled" value={result.stats?.total_hours_scheduled??'—'} tone="peach"/><Stat icon={AlertCircle} label="Hard constraint violations" value={result.stats?.hard_constraint_violations??'—'} tone="cream"/><Stat icon={CheckCircle2} label="Solver status" value={result.stats?.solver_status||result.status||'—'} tone="lavender"/></div>
    <section className="panel"><div className="panel-head no-print"><div><h3>Choose a division</h3><p>Official SDMCET Landscape A4 layout — select a division to view, print, or export PDF.</p></div></div>
    <div className="division-pills no-print">{divisions.map(d=><button key={d.id} className={selectedDivision===d.id?'active':''} onClick={()=>setSelectedDivision(d.id)}>{d.name}</button>)}</div>
    <Timetable data={result.division_view?.[selectedDivision]||[]} courses={courses} slots={slots} rooms={rooms} division={divisions.find(d=>d.id===selectedDivision)} divisionId={selectedDivision} title={divisionName(selectedDivision)} empty={!result.division_view?.[selectedDivision]} onPrint={()=>window.print()}/></section>
    <section className="panel mt-panel no-print"><div className="panel-head"><div><h3>Generation verification</h3><p>Constraint metrics returned by the backend solver.</p></div></div>
    <div className="verification-grid">{[['Faculty clashes',result.stats?.teacher_clashes],['Room clashes',result.stats?.room_clashes],['Division clashes',result.stats?.division_clashes],['Batch clashes',result.stats?.batch_clashes],['Total violations',result.stats?.hard_constraint_violations],['Solve time',result.stats?.solve_time_seconds+' s']].map(([k,v])=><div className="verify-item" key={k}><CheckCircle2 size={17}/><span>{k}</span><b>{v??'—'}</b></div>)}</div></section></>
    :<div className="empty-state"><div className="empty-icon"><CalendarDays size={30}/></div><h3>No generated timetable yet</h3><p>Complete the allocation review and generate all semesters together.</p><button className="btn-primary" onClick={()=>setPage('allocation')}>Go to timetable setup <ArrowRight size={16}/></button></div>}</>}
   </div>
   <footer className="footer"><span>CampusFlow · SDMCET CSE</span><span>Academic timetable management</span></footer>
  </main>
 </div>
}

function PageTitle({eyebrow,title,sub}){return <div className="page-title"><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{sub}</p></div>}
function Stat({icon:Icon,label,value,tone}){return <div className="stat-card"><div className={'stat-icon '+tone}><Icon size={19}/></div><div><span>{label}</span><b>{value}</b></div></div>}
function Field({label,children}){return <label className="field"><span>{label}</span>{children}</label>}
function Quick({icon:Icon,title,sub,onClick}){return <button className="quick-row" onClick={onClick}><div className="quick-icon"><Icon size={18}/></div><div><b>{title}</b><small>{sub}</small></div><ArrowRight size={16}/></button>}

const DAY_SHORT={Monday:'Mon',Tuesday:'Tue',Wednesday:'Wed',Thursday:'Thu',Friday:'Fri',Saturday:'Sat'};
const OFFICIAL_COLS=[
  {id:1,top:'8:00 to',bot:'9:00 AM',breakType:null},
  {id:2,top:'9:00 to',bot:'10:00 AM',breakType:null},
  {id:3,top:'10:00 AM',bot:'10:30 AM',breakType:'TEA'},
  {id:4,top:'10:30 to',bot:'11:30 AM',breakType:null},
  {id:5,top:'11:30 to',bot:'12:30 PM',breakType:null},
  {id:6,top:'12:30 to',bot:'1:30 PM',breakType:null},
  {id:7,top:'1:30 to',bot:'2:30 PM',breakType:'LUNCH'},
  {id:8,top:'2:30 to',bot:'3:30 PM',breakType:null},
  {id:9,top:'3:30 to',bot:'4:30 PM',breakType:null},
  {id:10,top:'4:30 to',bot:'5:00 PM',breakType:null},
];
const shortRoom=name=>{
  const r=String(name||'').trim();
  if(r.toLowerCase().startsWith('hall no.')) return 'R No - '+r.split('.')[1].trim();
  if(r.toLowerCase().startsWith('room no.')) return 'R No - '+r.split('.')[1].trim();
  return r;
};

function Timetable({data,courses=[],slots,rooms=[],division=null,divisionId='',isFacultyView=false,title,empty,onPrint}){
 const [selectedDay,setSelectedDay]=useState('All days');
 const [selectedElectiveGroup,setSelectedElectiveGroup]=useState('All groups');
 const [academicYear,setAcademicYear]=useState('ODD AY 2026-27');
 const [wefDate,setWefDate]=useState('');

 const defaultWef=division?.semester===1?'03-08-2026':'12-08-2026';
 const effectiveWef=wefDate||defaultWef;
 const semRoman=division?semLabel(division.semester):'—';
 const divSection=division?`Div-${division.section}`:title;
 const hallObj=rooms.find(r=>r.id===division?.default_room_id);
 const hallName=hallObj?.name||division?.default_room_id||'';
 const hallDisplay=hallName?(hallName.toLowerCase().startsWith('hall no.')?'Hall No.:'+hallName.split('.')[1].trim():`Hall No.: ${hallName}`):'';

 const electiveGroupOptions=useMemo(()=>{
   const names=new Set();
   (data||[]).forEach(c=>{
     if(c.elective_group_name) names.add(c.elective_group_name);
     else if(c.student_group && c.student_group!=='Full Class') names.add(c.student_group);
   });
   return [...names];
 },[data]);

 const filteredData=useMemo(()=>{
   if(selectedElectiveGroup==='All groups') return data||[];
   return (data||[]).filter(c=>{
     const isElec=Boolean(c.elective_group_name||c.elective_group_id||['open_elective','department_elective'].includes(c.subject_category));
     if(!isElec) return true;
     return c.elective_group_name===selectedElectiveGroup||c.student_group===selectedElectiveGroup;
   });
 },[data,selectedElectiveGroup]);

 const visibleDays=selectedDay==='All days'?DAYS:[selectedDay];
 const byDay=Object.fromEntries(DAYS.map(d=>[d,{}]));
 filteredData.forEach(c=>{if(byDay[c.day]){const k=String(c.slot_id);(byDay[c.day][k]??=[]).push(c)}});

 // Course details table: merge integrated theory+lab courses under official syllabus entry,
 // deduplicate elective rows cleanly, and stable-sort descending by Credits (preserving syllabus order)
 const divCatalogMap=useMemo(()=>{
   const map={};
   (courses||[]).forEach(x=>{
     if(divisionId&&x.division_id!==divisionId) return;
     const k=`${x.code}|${x.division_id}`;
     const existing=map[k];
     if(!existing||(existing.type==='lab'&&x.type!=='lab')) map[k]=x;
   });
   return map;
 },[courses,divisionId]);

 const courseRows=useMemo(()=>{
   const elecGroupByCode={};
   filteredData.forEach(c=>{
     const isElec=Boolean(c.elective_group_name||c.elective_group_id||['open_elective','department_elective'].includes(c.subject_category));
     const grp=c.student_group||c.elective_group_name||'';
     if(isElec&&grp&&grp!=='Full Class') elecGroupByCode[`${c.course_code}|${c.division_id}`]=grp;
   });
   const rowsMap={};
   filteredData.forEach((c,seqIdx)=>{
     const isElec=Boolean(c.elective_group_name||c.elective_group_id||['open_elective','department_elective'].includes(c.subject_category));
     let grp=isElec?(c.student_group||c.elective_group_name||''):'';
     if(!grp&&elecGroupByCode[`${c.course_code}|${c.division_id}`]) grp=elecGroupByCode[`${c.course_code}|${c.division_id}`];
     const key=`${c.course_code}|${c.division_id}|${grp}`;
     const src=divCatalogMap[`${c.course_code}|${c.division_id}`]||courses.find(x=>x.code===c.course_code&&x.division_id===c.division_id&&x.type!=='lab')||courses.find(x=>x.code===c.course_code&&x.division_id===c.division_id);
     const isLabRow=Boolean(c.is_lab||c.type==='lab'||(src&&src.type==='lab'));
      const facs=(isLabRow?[c.primary_teacher_name]:[c.primary_teacher_name,...(c.secondary_teacher_names||[])]).filter(Boolean);
      const sharedDivs=c.shared_divisions||[];
      const divLabel=sharedDivs.length>1?sharedDivs.map(did=>`Div ${String(did).split('_').slice(-1)[0]}`).join(' + '):'';
      const combCnt=Number(c.combined_student_count||0);
      const elecParts=[];
      if(divLabel) elecParts.push(divLabel);
      if(combCnt>0&&sharedDivs.length>1) elecParts.push(`${combCnt} students`);
      if((c.student_allocations||[]).length) elecParts.push(c.student_allocations.join(', '));
      const allocSuffix=elecParts.length?` (${grp}: ${elecParts.join(' | ')})`:(grp?` (${grp})`:'');
     if(rowsMap[key]){
       const curFacs=rowsMap[key].instructor.split(' / ').filter(Boolean);
       facs.forEach(fn=>{if(!curFacs.includes(fn)) curFacs.push(fn)});
       rowsMap[key].instructor=curFacs.join(' / ');
       if(isElec&&grp&&grp!=='Full Class'){
         const allocLabel=(c.student_allocations||[]).length?` (${grp}: ${c.student_allocations.join(', ')})`:` (${grp})`;
         rowsMap[key].title=(src?.name||c.course_name||c.course_code)+allocSuffix;
       }
       return;
     }
     const isIntegrated=Boolean(src&&(src.type!=='lab'||(src.lecture_hours||0)>0));
     const crVal=isIntegrated?Number(src.credits??0):(src?(src.type==='lab'?1:Number(src.credits??0)):(c.is_lab?1:Number(c.credits??3)));
     const ltpText=src?`${src.lecture_hours||0}-${src.tutorial_hours||0}-${src.practical_hours||0}`:(c.is_lab?'0-0-2':'3-0-0');
     const allocLabel=(c.student_allocations||[]).length?` (${grp}: ${c.student_allocations.join(', ')})`:(grp?` (${grp})`:'');
     const baseTitle=isIntegrated?src.name:(c.course_name||src?.name||c.course_code);
     const titleText=baseTitle+((isElec||elecGroupByCode[`${c.course_code}|${c.division_id}`])&&grp&&grp!=='Full Class'?allocSuffix:'');
     const sylOrd=Number(src?.syllabus_order||0);
     rowsMap[key]={
       key,
       code:c.course_code,
       title:titleText,
       credits:crVal,
       creditsDisplay:(crVal===0||(src&&src.type==='audit'))?'Audit':String(crVal),
       ltp:ltpText,
       instructor:facs.join(' / '),
       syllabusOrder:sylOrd>0?sylOrd:(10000+seqIdx),
       seq:seqIdx
     };
   });
   return Object.values(rowsMap).sort((a,b)=>(b.credits-a.credits)||(a.syllabusOrder-b.syllabusOrder)||(a.seq-b.seq));
 },[filteredData,divCatalogMap,courses]);
 const totalCredits=courseRows.reduce((acc,r)=>acc+(typeof r.credits==='number'?r.credits:0),0);

 const isMergedPairStart=(day,slotId)=>{
   const cur=byDay[day]?.[String(slotId)]||[];
   if(!cur.length) return false;
   if(cur.some(c=>c.is_lab&&c.consecutive_index===1)) return true;
   if([1,4,8].includes(slotId)&&cur.length===1){
     const nxt=byDay[day]?.[String(slotId+1)]||[];
     if(nxt.length===1&&nxt[0].course_code===cur[0].course_code&&nxt[0].consecutive_index===2) return true;
   }
   return false;
 };

 const renderOfficialCellContent=(entries,isMergedLab)=>{
   if(!entries||!entries.length) return null;
   if(isMergedLab){
     const parts=entries.map(e=>`${e.course_code}${e.batch_name&&e.batch_name!=='Full Class'?` (${e.batch_name})`:''}`);
     return <div className="sdmcet-cell-text">{parts.join(' / ')}</div>;
   }
   const hasElec=entries.some(e=>e.elective_group_name||e.elective_group_id||['open_elective','department_elective'].includes(e.subject_category));
   if(hasElec||entries.length>1){
     return <div className="sdmcet-cell-text">
       {entries.map((e,idx)=>{
         const grp=e.student_group||e.elective_group_name||(e.batch_name!=='Full Class'?e.batch_name:'');
         const rm=shortRoom(e.room_name);
         const sharedDivs=e.shared_divisions||[];
         const divTag=sharedDivs.length>1?` [${sharedDivs.map(did=>`Div ${String(did).split('_').slice(-1)[0]}`).join(' + ')}]`:'';
         const alloc=(e.student_allocations||[]).length?` [${e.student_allocations.join(',')}]`:'';
         return <div key={e.entry_id||idx}>
           {e.course_code}{grp?` (${grp})`:''}{divTag}{alloc}{rm?` ${rm}`:''}{idx<entries.length-1?' /':''}
         </div>;
       })}
     </div>;
   }
   const e=entries[0];
   return <div className="sdmcet-cell-text">
     <div>{e.course_code}</div>
     {isFacultyView&&<div className="sdmcet-cell-sub">{e.division_name} · {shortRoom(e.room_name)}</div>}
   </div>;
 };

 const downloadPdf=()=>{
   const targetDiv=divisionId||(data?.[0]?.division_id)||'SEM5_DIV_A';
   const qs=new URLSearchParams({academic_year:academicYear,wef_date:effectiveWef});
   window.open(`${API}/api/timetable/export/pdf/${encodeURIComponent(targetDiv)}?${qs.toString()}`,'_blank');
 };

 if(empty)return <div className="empty-state compact-empty"><div className="empty-icon"><CalendarDays size={26}/></div><h3>Timetable not loaded</h3><p>Click "View timetable" to request the latest schedule from the backend. If generation has not been run, generate it from the admin workspace first.</p></div>;

 return <div className="sdmcet-wrapper">
  {/* Screen-only toolbar (hidden when printing) */}
  <div className="sdmcet-toolbar no-print">
    <div className="day-choice-menu timetable-day-menu">{['All days',...DAYS].map(day=><button type="button" key={day} className={selectedDay===day?'active':''} onClick={()=>setSelectedDay(day)}>{day}</button>)}</div>
    {electiveGroupOptions.length>0&&<div className="day-choice-menu timetable-day-menu">
      <button type="button" className={selectedElectiveGroup==='All groups'?'active':''} onClick={()=>setSelectedElectiveGroup('All groups')}>All Elective Groups</button>
      {electiveGroupOptions.map(eg=><button type="button" key={eg} className={selectedElectiveGroup===eg?'active':''} onClick={()=>setSelectedElectiveGroup(eg)}>{eg}</button>)}
    </div>}
    <div className="sdmcet-toolbar-right">
      <label className="sdmcet-meta-input"><span>Academic Year</span><input value={academicYear} onChange={e=>setAcademicYear(e.target.value)}/></label>
      <label className="sdmcet-meta-input"><span>w.e.f.</span><input value={effectiveWef} onChange={e=>setWefDate(e.target.value)}/></label>
      <button type="button" className="btn-outline" onClick={onPrint}><Printer size={15}/> Print</button>
      {!isFacultyView&&<button type="button" className="btn-primary" onClick={downloadPdf}><Download size={15}/> Download Official PDF</button>}
    </div>
  </div>

  {/* Official SDMCET Landscape Document */}
  <div className="sdmcet-sheet">
   {/* 1. OFFICIAL HEADER */}
   <div className="sdmcet-header">
     <div className="sdmcet-header-center">
       <div className="sdmcet-college">SDM College of Engineering and Technology, Dharwad</div>
       <div className="sdmcet-dept">Department of Computer Science &amp; Engineering</div>
       <div className="sdmcet-title">TIME TABLE</div>
     </div>
     <div className="sdmcet-header-right">
       <div><b>{academicYear}</b> &nbsp;&nbsp; <b>{divSection}</b></div>
       <div>w.e.f {effectiveWef}</div>
     </div>
   </div>
   <div className="sdmcet-subheader">
     {!isFacultyView ? <><div><b>SEM: {semRoman}</b></div><div><b>{hallDisplay}</b></div></> : <div><b>Faculty: {title}</b></div>}
   </div>

   {/* 2. MAIN TIMETABLE STRUCTURE */}
   <div className="table-wrap sdmcet-table-wrap">
    <table className="sdmcet-grid">
     <thead>
      <tr>
       <th className="sdmcet-days-col">Days</th>
       {OFFICIAL_COLS.map(col=><th key={col.id} className={col.breakType?'sdmcet-break-head':''}>
         <div>{col.top}</div>
         <div>{col.bot}</div>
       </th>)}
      </tr>
     </thead>
     <tbody>
      {visibleDays.map((day,rowIdx)=>{
        const cells=[];
        let i=0;
        while(i<OFFICIAL_COLS.length){
          const col=OFFICIAL_COLS[i];
          if(col.breakType){
            if(rowIdx===0){
              const verticalLetters=col.breakType==='TEA'
                ?['T','E','A','\u00A0','B','R','E','A','K']
                :['L','U','N','C','H','\u00A0','B','R','E','A','K'];
              cells.push(<td key={`${day}-brk-${col.id}`} rowSpan={visibleDays.length} className="sdmcet-break-col">
                <div className="sdmcet-vertical-break">{verticalLetters.map((ch,k)=><span key={k}>{ch}</span>)}</div>
              </td>);
            }
            i++;
            continue;
          }
          if(day==='Saturday'&&col.id>=6){
            cells.push(<td key={`${day}-${col.id}`} className="sdmcet-sat-closed"/>);
            i++;
            continue;
          }
          if([1,4,8].includes(col.id)&&isMergedPairStart(day,col.id)&&i+1<OFFICIAL_COLS.length&&!OFFICIAL_COLS[i+1].breakType){
            const labs=(byDay[day]?.[String(col.id)]||[]).filter(c=>c.consecutive_index===1);
            cells.push(<td key={`${day}-${col.id}`} colSpan={2} className="sdmcet-cell">{renderOfficialCellContent(labs,true)}</td>);
            i+=2;
            continue;
          }
          if([2,5,9].includes(col.id)&&isMergedPairStart(day,col.id-1)){
            i++;
            continue;
          }
          const entries=(byDay[day]?.[String(col.id)]||[]).filter(c=>!c.is_lab||c.consecutive_index===1);
          cells.push(<td key={`${day}-${col.id}`} className="sdmcet-cell">{renderOfficialCellContent(entries,false)}</td>);
          i++;
        }
        return <tr key={day}><th className="sdmcet-day-cell">{DAY_SHORT[day]}</th>{cells}</tr>;
      })}
     </tbody>
    </table>
   </div>

   {/* 4. COURSE DETAILS TABLE */}
   <div className="table-wrap sdmcet-table-wrap">
    <table className="sdmcet-course-table">
     <thead>
      <tr>
       <th style={{width:'12%'}}>Course Code</th>
       <th style={{width:'38%'}}>Course Title</th>
       <th style={{width:'8%',textAlign:'center'}}>Credits</th>
       <th style={{width:'9%',textAlign:'center'}}>L-T-P</th>
       <th style={{width:'33%'}}>Course Instructor</th>
      </tr>
     </thead>
     <tbody>
      {courseRows.map(r=><tr key={r.key}>
       <td>{r.code}</td>
       <td>{r.title}</td>
       <td style={{textAlign:'center'}}>{r.creditsDisplay}</td>
       <td style={{textAlign:'center'}}>{r.ltp}</td>
       <td>{r.instructor}</td>
      </tr>)}
      {!courseRows.length&&<tr><td colSpan={5} style={{textAlign:'center'}}>No courses scheduled for this selection.</td></tr>}
      <tr className="sdmcet-total-row">
       <td colSpan={2} style={{textAlign:'center'}}><b>Total</b></td>
       <td style={{textAlign:'center'}}><b>{totalCredits}</b></td>
       <td></td>
       <td></td>
      </tr>
     </tbody>
    </table>
   </div>

   {/* 5. SIGNATURE SECTION */}
   <div className="sdmcet-signatures">
     <div className="sdmcet-sig-box"><div className="sdmcet-sig-space"/><b>HOD CSE</b></div>
     <div className="sdmcet-sig-box"><div className="sdmcet-sig-space"/><b>Principal</b></div>
   </div>
  </div>
 </div>;
}

export default App;
