import { useEffect, useState } from 'react'
import { CalendarDays, Menu, X, RotateCw, LayoutDashboard, Wheat, ChartNoAxesCombined, Network, Truck, Recycle, Store, Info, MapPin } from 'lucide-react'
import { loadResource } from './services/api'
import Overview from './pages/Overview'
import Workspace from './pages/Workspace'
import { About, Pending } from './pages/Details'
import './App.css'

const pages = [
  ['overview', 'Overview', LayoutDashboard],
  ['planner', 'Harvest planner', Wheat],
  ['forecast', 'Demand forecast', ChartNoAxesCombined],
  ['allocation', 'Market allocation', Network],
  ['transport', 'Transportation analysis', Truck],
  ['surplus', 'Surplus management', Recycle],
  ['buyers', 'Alternative buyers', Store],
  ['about', 'About', Info],
]

function currentPage() {
  return pages.find(([id]) => location.hash === '#' + id) || pages[0]
}

export default function App() {
  const [[id, title, Icon], navigate] = useState(currentPage)
  const [open, setOpen] = useState(false)
  const [resources, update] = useState({})
  const [version, refresh] = useState(0)
  const loading = Object.keys(resources).length < 4

  useEffect(() => {
    function change() {
      navigate(currentPage())
      setOpen(false)
      window.scrollTo(0, 0)
    }
    function close(event) { if (event.key === 'Escape') setOpen(false) }
    window.addEventListener('hashchange', change)
    window.addEventListener('keydown', close)
    return () => {
      window.removeEventListener('hashchange', change)
      window.removeEventListener('keydown', close)
    }
  }, [])

  useEffect(() => {
    let active = true
    for (const path of ['health', 'crops', 'markets', 'model/status']) {
      const save = result => {
        if (active) update(prev => ({ ...prev, [path]: result }))
      }
      loadResource(path).then(data => save({ data }), error => save({ error: error.message }))
    }
    return () => { active = false }
  }, [version])

  const [date] = useState(() => new Date().toLocaleDateString('en-GB', {
    weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
  }))

  return <>
    {open && <button aria-label="Dismiss navigation" className="shade" onClick={() => setOpen(false)} />}
    <aside className={open ? 'open' : ''}>
      <a className="brand" href="#overview" onClick={() => setOpen(false)}>
        <img src="/farm.svg" alt="" width="40" />Farm2Market
      </a>
      <button className="mobile close" aria-label="Close navigation" onClick={() => setOpen(false)}><X /></button>
      <nav id="navigation">
        {pages.map(([key, text, Glyph], index) => <div key={key}>
          {[0, 3, 7].includes(index) && <div className="eyebrow">{index === 0 ? 'Workspace' : index === 3 ? 'Distribution' : 'Project'}</div>}
          <a href={'#' + key} aria-current={key === id ? 'page' : undefined} onClick={() => setOpen(false)}>
            <Glyph size={19} />{text}
          </a>
        </div>)}
      </nav>
      <div className="region"><MapPin size={18} /> Karnataka, India</div>
    </aside>
    <main>
      <header>
        <button className="mobile" aria-label="Open navigation" aria-controls="navigation" aria-expanded={open} onClick={() => setOpen(true)}><Menu /></button>
        <h1>{title}</h1>
        <span className="today"><CalendarDays size={17} />{date}</span>
        <button className="refresh" aria-label="Refresh service status" title="Refresh service status" disabled={loading}
          onClick={() => { update({}); refresh(version + 1) }}><RotateCw size={17} /></button>
      </header>
      <div className="content" key={id}>
        {id === 'overview' ? <Overview resources={resources} /> :
          id === 'planner' || id === 'forecast' ? <Workspace planner={id === 'planner'} resources={resources} /> :
          id === 'about' ? <About /> : <Pending id={id} Icon={Icon} />}
      </div>
    </main>
  </>
}
