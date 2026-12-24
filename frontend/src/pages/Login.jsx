import React, { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BriefcaseBusiness, LockKeyhole, Mail, Users } from "lucide-react";
import { useAuth } from "../App";

export default function Login() {
  const { login, googleLogin } = useAuth();
  const nav = useNavigate();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [googleMessage, setGoogleMessage] = useState("");
  const googleButton = useRef(null);
  const googleLoginRef = useRef(googleLogin);
  const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID;
  googleLoginRef.current = googleLogin;

  useEffect(() => {
    if (!googleClientId) {
      setGoogleMessage("Google sign-in is not configured. Use email and password for now.");
      return;
    }

    const renderGoogleButton = () => {
      if (!window.google?.accounts?.id || !googleButton.current) {
        setGoogleMessage("Google sign-in could not load. Use email and password for now.");
        return;
      }
      window.google.accounts.id.initialize({
        client_id: googleClientId,
        callback: async ({ credential }) => {
          setError("");
          try {
            await googleLoginRef.current(credential);
            nav("/");
          } catch (err) {
            setError(err.message);
          }
        },
      });
      googleButton.current.replaceChildren();
      window.google.accounts.id.renderButton(googleButton.current, {
        theme: "outline",
        size: "large",
        text: "continue_with",
        width: 360,
      });
    };

    let script = document.querySelector("script[data-google-identity]");
    if (window.google?.accounts?.id) {
      renderGoogleButton();
    } else if (script) {
      script.addEventListener("load", renderGoogleButton, { once: true });
    } else {
      script = document.createElement("script");
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      script.defer = true;
      script.dataset.googleIdentity = "true";
      script.onload = renderGoogleButton;
      script.onerror = () => setGoogleMessage("Google sign-in could not load. Use email and password for now.");
      document.head.appendChild(script);
    }
  }, [googleClientId, nav]);

  const submit = async e => {
    e.preventDefault();
    setError("");
    try { await login(form); nav("/"); }
    catch (err) { setError(err.message); }
  };

  return (
    <div className="auth-page">
      <div className="auth-visual">
        <div className="visual-logo"><BriefcaseBusiness size={30}/><b>WorkBridge</b></div>
        <div className="visual-copy">
          <p className="eyebrow">CONNECT • WORK • GROW</p>
          <h1>Small tasks.<br/>Big opportunities.</h1>
          <p>Find flexible work, discover skilled people, and turn practical skills into real experience.</p>
        </div>
        <div className="people-art">
          <div className="person person-one">👨‍💻</div>
          <div className="person person-two">👩‍💼</div>
          <div className="store">🏪</div>
        </div>
      </div>

      <div className="auth-card-wrap">
        <form className="auth-card" onSubmit={submit}>
          <div className="center">
            <div className="auth-icon"><Users size={25}/></div>
            <h2>Welcome back</h2>
            <p className="muted">Log in to continue to your account</p>
          </div>
          {error && <div className="alert error">{error}</div>}
          <label>Email or Username</label>
          <div className="input-icon"><Mail size={17}/><input value={form.email} onChange={e=>setForm({...form,email:e.target.value})} placeholder="you@example.com" /></div>
          <label>Password</label>
          <div className="input-icon"><LockKeyhole size={17}/><input type="password" value={form.password} onChange={e=>setForm({...form,password:e.target.value})} placeholder="••••••••" /></div>
          <button className="btn primary full">Log In</button>
          <div className="or"><span>OR</span></div>
          {googleClientId ? <div className="google-signin-button" ref={googleButton} /> : <button type="button" className="btn outline full" disabled>Continue with Google</button>}
          {googleMessage && <p className="demo-note">{googleMessage}</p>}
          <p className="auth-bottom">Don't have an account? <Link to="/register">Sign up</Link></p>
          <p className="demo-note">Demo after seeding: worker@example.com / password123</p>
        </form>
      </div>
    </div>
  );
}
