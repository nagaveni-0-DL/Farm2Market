import { useEffect, useState } from 'react'
import { CalendarDays, Check, Gauge, Menu, X, RotateCw, LayoutDashboard, Wheat, ChartNoAxesCombined, Network, Truck, Recycle, Store, Info, MapPin } from 'lucide-react'
import { loadResource } from './services/api'
import Overview from './pages/Overview'
import Workspace from './pages/Workspace'
import Analysis from './pages/Analysis'
import Performance from './pages/Performance'
import { savedPlan } from './utils/harvest'
import { About } from './pages/Details'
import './App.css'
import './results.css'

const pages = [
  ['overview', 'Harvest summary', LayoutDashboard],
  ['planner', 'Sell my crops', Wheat],
  ['forecast', 'Market demand', ChartNoAxesCombined],
  ['allocation', 'Where to sell', Network],
  ['transport', 'Delivery costs', Truck],
  ['surplus', 'Leftover crops', Recycle],
  ['buyers', 'Other buyers', Store],
  ['performance', 'Model performance', Gauge],
  ['about', 'About', Info],
]

function currentPage() {
  return pages.find(([id]) => location.hash === '#' + id) || pages[0]
}

import { Language, useText } from './language'

export default function App() {
  const [lang, setLang] = useState(() => {
    try { return localStorage.getItem('farm.language') === 'kn' ? 'kn' : 'en' }
    catch { return 'en' }
  })
  useEffect(() => {
    document.documentElement.lang = lang
    try { localStorage.setItem('farm.language', lang) } catch { /* Session only */ }
  }, [lang])
  return <Language.Provider value={lang}><Dashboard lang={lang} setLang={setLang} /></Language.Provider>
}

function Dashboard({ lang, setLang }) {
  const t = useText()
  const [[id, title, Icon], navigate] = useState(currentPage)
  const [plan, setPlan] = useState(savedPlan)
  const [analysis, setAnalysis] = useState(null)
  function changePlan(next) {
    setAnalysis(null)
    setPlan(next)
  }
  const [open, setOpen] = useState(false)
  useEffect(() => {
    const desktop = matchMedia('(min-width:1021px)')
    function reset() { setOpen(false) }
    desktop.addEventListener('change', reset)
    if (open) document.querySelector('.close').focus()
    return () => {
      desktop.removeEventListener('change', reset)
      if (open) document.querySelector('header .mobile')?.focus()
    }
  }, [open])
  const [resources, update] = useState({})
  const [version, refresh] = useState(0)
  const loading = Object.keys(resources).length < 4

  useEffect(() => {
    function change() {
      navigate(currentPage())
      setOpen(false)
      requestAnimationFrame(() => document.querySelector('h1')?.focus())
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

  const [today] = useState(() => new Date())
  const date = today.toLocaleDateString(lang === 'kn' ? 'kn-IN' : 'en-GB', {
    weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
  })

  return <>
    {open && <button tabIndex={-1} aria-label={t('Close navigation')} className="shade" onClick={() => setOpen(false)} />}
    <aside className={open ? 'open' : ''}>
      <a className="brand" href="#overview" onClick={() => setOpen(false)}>
        <img src="/farm.svg" alt="" width="42" /><span>Farm<span className="gold">2</span>Market</span>
      </a>
      <button className="mobile close" aria-label={t('Close navigation')} onClick={() => setOpen(false)}><X /></button>
      <nav id="navigation">
        {pages.map(([key, text, Glyph], index) => <div key={key}>
          {[0, 3, 7].includes(index) && <div className="eyebrow">{t(index === 0 ? 'My harvest' : index === 3 ? 'Selling and delivery' : 'Technical Insights')}</div>}
          <a href={'#' + key} aria-current={key === id ? 'page' : undefined} onClick={() => setOpen(false)}>
            <Glyph size={19} />{t(text)}
          </a>
        </div>)}
      </nav>
      <div className="region"><MapPin size={18} />{t('Karnataka, India')}</div>
    </aside>
    <main inert={open}>
      <header>
        <button className="mobile" aria-label={t('Open navigation')} aria-controls="navigation" aria-expanded={open} onClick={() => setOpen(true)}><Menu /></button>
        <a className="mobile-brand" href="#overview" aria-label="Farm2Market"><img src="/farm.svg" alt="" width="34" /></a>
        <h1 tabIndex="-1">{t(title)}</h1>
        <span className="today"><CalendarDays size={17} />{date}</span>
        <div className="languages" role="group" aria-label={t('Language')}>{['en','kn'].map(code =>
          <button key={code} lang={code} aria-pressed={lang === code} onClick={() => setLang(code)}>
            {lang === code && <Check size={16} aria-hidden="true" />}{code === 'kn' ? 'ಕನ್ನಡ' : 'English'}
          </button>)}</div>
        <button className="refresh" aria-label={t('Refresh service status')} title={t('Refresh service status')} disabled={loading}
          onClick={() => { update({}); refresh(version + 1) }}><RotateCw size={17} /></button>
      </header>
      <div className="content" key={id}>
        {id === 'overview' ? <Overview analysis={analysis} resources={resources} /> :
          id === 'planner' || id === 'forecast' ? <Workspace plan={plan} changePlan={changePlan} onAnalysis={setAnalysis} planner={id === 'planner'} resources={resources} /> :
          id === 'performance' ? <div lang="en"><Performance /></div> :
            id === 'about' ? <div lang="en"><About /></div> : <Analysis data={analysis} id={id} Icon={Icon} />}
      </div>
    </main>
  </>
}
