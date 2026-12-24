import React, { useEffect, useState } from "react";
import { CheckCircle2, MapPin, Save, BriefcaseBusiness, Mail, Phone, Users, Trash2 } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../App";
import { useSearchParams } from "react-router-dom";

export default function Profile() {
  const { user, setUser }=useAuth();
  const [searchParams] = useSearchParams();
  const [form,setForm]=useState({name:"",phone:"",location:"",bio:"",skills:"",availability:"Flexible"});
  const [apps,setApps]=useState([]);
  const [postedJobs,setPostedJobs]=useState([]);
  const [applicantsByJob,setApplicantsByJob]=useState({});
  const [loadingApplicants,setLoadingApplicants]=useState("");
  const [applicantError,setApplicantError]=useState("");
  const [deletingJob,setDeletingJob]=useState("");
  const [postedJobError,setPostedJobError]=useState("");

  useEffect(()=>{
    setForm({name:user.name||"",phone:user.phone||"",location:user.location||"",bio:user.bio||"",skills:(user.skills||[]).join(", "),availability:user.availability||"Flexible"});
    api.applications().then(r=>setApps(r.applications));
    api.myJobs().then(r=>setPostedJobs(r.jobs)).catch(()=>{});
  },[user]);

  useEffect(()=>{
    const jobId=searchParams.get("job");
    if(jobId) loadApplicants(jobId);
  },[searchParams]);

  const loadApplicants=async jobId=>{
    setApplicantError("");
    setLoadingApplicants(jobId);
    try{
      const result=await api.jobApplicants(jobId);
      setApplicantsByJob(current=>({...current,[jobId]:result.applicants}));
    }catch(error){setApplicantError(error.message);}
    finally{setLoadingApplicants("");}
  };

  const save=async()=>{
    const r=await api.updateMe({...form,skills:form.skills.split(",").map(x=>x.trim()).filter(Boolean)});
    setUser(r.user);
  };

  const deleteJob=async job=>{
    if(!window.confirm(`Delete "${job.title}"? Its applications will also be removed.`)) return;
    setPostedJobError("");
    setDeletingJob(job._id);
    try{
      await api.deleteJob(job._id);
      setPostedJobs(current=>current.filter(item=>item._id!==job._id));
      setApplicantsByJob(current=>{
        const updated={...current};
        delete updated[job._id];
        return updated;
      });
    }catch(error){setPostedJobError(error.message);}
    finally{setDeletingJob("");}
  };

  return <div className="page">
    <div className="profile-head card">
      <div className="profile-avatar">{user.name?.charAt(0)}</div>
      <div><h1>{user.name}</h1><p className="muted">{user.role==="worker"?"Student / Worker":"Small Business"} · <MapPin size={15}/> {user.location||"Location not added"}</p></div>
      <div className="profile-stat"><b>{user.completedTasks||0}</b><span>Completed tasks</span></div>
      <div className="profile-stat"><b>{user.verifiedSkills?.length||0}</b><span>Verified skills</span></div>
    </div>
    <div className="profile-layout">
      <section className="card form-card">
        <div className="section-head"><h2>Profile information</h2><button className="btn primary small" onClick={save}><Save size={16}/> Save</button></div>
        <label>Name</label><input value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/>
        <label>Email</label><div className="profile-contact"><Mail size={16}/><span>{user.email}</span></div>
        <label>Mobile number</label><input type="tel" value={form.phone} onChange={e=>setForm({...form,phone:e.target.value})} placeholder="Include country code"/>
        <label>Location</label><input value={form.location} onChange={e=>setForm({...form,location:e.target.value})}/>
        <label>Availability</label><select value={form.availability} onChange={e=>setForm({...form,availability:e.target.value})}><option>Flexible</option><option>Weekdays</option><option>Weekends</option></select>
        <label>Skills</label><input value={form.skills} onChange={e=>setForm({...form,skills:e.target.value})}/>
        <label>About</label><textarea rows="5" value={form.bio} onChange={e=>setForm({...form,bio:e.target.value})}/>
      </section>
      <aside className="card">
        <h2>Skills</h2>
        <div className="chips">{(user.skills||[]).map(s=><span className="chip" key={s}>{s}</span>)}</div>
        <h2 className="mt">Verified</h2>
        {(user.verifiedSkills||[]).map(s=><div className="verified" key={s}><CheckCircle2 size={16}/> {s}</div>)}
      </aside>
    </div>
    {!!postedJobs.length && <section className="profile-section">
      <div className="section-head"><div><p className="eyebrow">YOUR TASKS</p><h2>My posted tasks</h2></div></div>
      {applicantError&&<div className="alert error">{applicantError}</div>}
      {postedJobError&&<div className="alert error">{postedJobError}</div>}
      <div className="posted-task-list">{postedJobs.map(job=><article className="card posted-task" key={job._id}>
        <div><span className="category">{job.category}</span><h3>{job.title}</h3><p className="muted">{job.applicants} applicant{job.applicants===1?"":"s"}</p></div>
        <div className="posted-task-actions">
          <button className="btn outline small" onClick={()=>loadApplicants(job._id)} disabled={loadingApplicants===job._id}><Users size={16}/>{loadingApplicants===job._id?"Loading...":"View applicants"}</button>
          <button className="btn outline small" onClick={()=>deleteJob(job)} disabled={deletingJob===job._id}><Trash2 size={16}/>{deletingJob===job._id?"Deleting...":"Delete task"}</button>
        </div>
        {applicantsByJob[job._id]&&<div className="applicant-list">
          {!applicantsByJob[job._id].length&&<p className="muted">No applicants yet.</p>}
          {applicantsByJob[job._id].map(candidate=><div className="applicant-row" key={candidate.id}>
            <div><b>{candidate.name}</b><span className="muted">{candidate.location||"Location not provided"} · {candidate.skills.join(", ")||"No skills listed"}</span></div>
            <div className="applicant-contact"><a href={`mailto:${candidate.email}`}><Mail size={15}/>{candidate.email}</a>{candidate.phone?<a href={`tel:${candidate.phone}`}><Phone size={15}/>{candidate.phone}</a>:<span className="muted">No mobile number added</span>}</div>
          </div>)}
        </div>}
      </article>)}</div>
    </section>}
    <section><div className="section-head"><h2>My applications</h2></div><div className="job-grid">{apps.map(j=><div className="card" key={j._id}><BriefcaseBusiness/><h3>{j.title}</h3><span className="status">{j.applicationStatus}</span></div>)}</div></section>
  </div>;
}
