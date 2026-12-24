import React, { useEffect, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { Bell, BriefcaseBusiness, Home, LogOut, MessageCircle, PlusCircle, Search, UserCircle } from "lucide-react";
import { useAuth } from "../App";
import { api } from "../api";

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [notifications, setNotifications] = useState([]);
  const [notificationsOpen, setNotificationsOpen] = useState(false);

  useEffect(() => {
    let active = true;
    const loadNotifications = () => {
      api.notifications()
        .then(result => { if (active) setNotifications(result.notifications); })
        .catch(() => {});
    };
    loadNotifications();
    const interval = window.setInterval(loadNotifications, 30000);
    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, [user?.id]);

  const out = () => { logout(); navigate("/login"); };
  const openNotification = async notification => {
    if (!notification.read) {
      try {
        await api.markNotificationRead(notification._id);
        setNotifications(items => items.map(item => item._id === notification._id ? { ...item, read: true } : item));
      } catch {}
    }
    setNotificationsOpen(false);
    if (notification.jobId) {
      navigate(notification.type === "application" ? `/profile?job=${notification.jobId}` : `/jobs/${notification.jobId}`);
    }
  };

  return (
    <header className="nav">
      <Link className="brand" to="/">
        <span className="brand-mark"><BriefcaseBusiness size={21}/></span>
        <span>WorkBridge</span>
      </Link>

      <nav>
        <NavLink to="/"><Home size={17}/> Home</NavLink>
        <NavLink to="/jobs"><Search size={17}/> Find Jobs</NavLink>
        <NavLink to="/post-task"><PlusCircle size={17}/> Post a Task</NavLink>
        <NavLink to="/profile"><UserCircle size={17}/> My Profile</NavLink>
        <NavLink to="/messages"><MessageCircle size={17}/> Messages</NavLink>
      </nav>

      <div className="nav-user">
        <div className="notification-wrap">
          <button className="icon-btn notification-trigger" onClick={() => setNotificationsOpen(open => !open)} aria-label="Notifications" aria-expanded={notificationsOpen}>
            <Bell size={19}/>
            {notifications.some(item => !item.read) && <span className="notification-count">{notifications.filter(item => !item.read).length}</span>}
          </button>
          {notificationsOpen && <section className="notification-panel" aria-label="Notifications">
            <div className="notification-heading"><b>Notifications</b><span>{notifications.filter(item => !item.read).length} new</span></div>
            {notifications.length ? notifications.slice(0, 8).map(item => <button className={`notification-item${item.read ? " read" : ""}`} key={item._id} onClick={() => openNotification(item)}>
              <span>{item.message}</span>
              <small>{new Date(item.createdAt).toLocaleString()}</small>
            </button>) : <p className="notification-empty">No notifications yet.</p>}
          </section>}
        </div>
        <span className="avatar">{user?.name?.charAt(0)?.toUpperCase()}</span>
        <span className="hide-mobile">{user?.name}</span>
        <button className="icon-btn" onClick={out} title="Logout"><LogOut size={18}/></button>
      </div>
    </header>
  );
}
