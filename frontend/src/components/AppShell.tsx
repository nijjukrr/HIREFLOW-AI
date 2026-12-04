import {
  AudioLines,
  BriefcaseBusiness,
  CalendarDays,
  ChartNoAxesCombined,
  ChevronDown,
  CircleGauge,
  FileUser,
  FlaskConical,
  LogOut,
  Menu,
  Settings,
  Sparkles,
  UsersRound,
  X,
} from "lucide-react";
import { useState, type PropsWithChildren } from "react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../lib/auth";

const activeItems = [
  { to: "/", label: "Overview", icon: CircleGauge },
  { to: "/jobs", label: "Jobs", icon: BriefcaseBusiness },
  { to: "/candidates", label: "Candidates", icon: UsersRound },
  { to: "/evaluations", label: "Evidence evaluation", icon: FileUser },
  { to: "/skill-gaps", label: "Skill Gap Intelligence", icon: ChartNoAxesCombined },
  { to: "/interviews", label: "Interviews", icon: AudioLines },
  { to: "/scheduling", label: "Scheduling", icon: CalendarDays },
  { to: "/evaluation-lab", label: "Evaluation lab", icon: FlaskConical },
  { to: "/execution-audit", label: "Execution audit", icon: ChartNoAxesCombined },
];

const plannedItems = [
  { label: "AI execution", icon: ChartNoAxesCombined },
];

export function AppShell({ children }: PropsWithChildren) {
  const { user, signOut } = useAuth();
  const [open, setOpen] = useState(false);
  const initials = user?.full_name
    .split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("");

  return (
    <div className="app-frame">
      <button className="mobile-menu" onClick={() => setOpen(true)} aria-label="Open navigation">
        <Menu size={21} />
      </button>
      {open && <button className="backdrop" onClick={() => setOpen(false)} aria-label="Close navigation" />}
      <aside className={`sidebar ${open ? "sidebar-open" : ""}`}>
        <div className="brand-row">
          <div className="brand-mark"><Sparkles size={18} /></div>
          <div><strong>HireFlow</strong><span>AI</span></div>
          <button className="close-menu" onClick={() => setOpen(false)}><X size={19} /></button>
        </div>
        <nav aria-label="Primary navigation">
          <p className="nav-label">Workspace</p>
          {activeItems.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === "/"} onClick={() => setOpen(false)}>
              <item.icon size={18} />{item.label}
            </NavLink>
          ))}
          <p className="nav-label nav-label-spaced">Intelligence</p>
          {plannedItems.map((item) => (
            <button className="planned-link" key={item.label} disabled title="Planned for a later milestone">
              <item.icon size={18} />{item.label}<span>Soon</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-footer">
          <button><Settings size={18} />Settings</button>
          <div className="identity">
            <div className="avatar">{initials}</div>
            <div><strong>{user?.full_name}</strong><span>{user?.organization_name}</span></div>
            <button onClick={signOut} aria-label="Sign out"><LogOut size={17} /></button>
          </div>
        </div>
      </aside>
      <main className="main-content">
        <header className="topbar">
          <div className="environment"><span />Development workspace</div>
          <button className="org-switcher">{user?.organization_name}<ChevronDown size={15} /></button>
        </header>
        {children}
      </main>
    </div>
  );
}

