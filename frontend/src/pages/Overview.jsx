import { useText } from '../language'
import { ArrowRight, Sprout, Server, Database, BrainCircuit, Wheat, ChartSpline, Route } from 'lucide-react'

import Analysis from './Analysis'

function Status({ icon: Icon, name, resource, value }) {
  const t = useText()
  const text = !resource ? 'Checking…' : resource.error ? 'Unavailable' : value
  return <article className="status card">
    <span className="tile"><Icon /></span>
    <div><small>{t(name)}</small>
      <strong className={!resource ? '' : resource.error || value !== 'Ready' && value !== 'Connected' ? 'wait' : 'ok'}>{t(text)}</strong>
    </div>
  </article>
}

export default function Overview({ resources, analysis }) {
  const t = useText()
  const { health, crops, markets, 'model/status': model } = resources
  const datasets = crops && markets && { error: crops.error || markets.error }
  return <>
    {analysis ? <Analysis id="overview" data={analysis} /> : <section className="hero">
      <div className="eyebrow"><Sprout size={18} /> Farm2Market</div>
      <h2>{t('Plan your harvest.')}<br /><em>{t('Reduce waste.')}</em></h2>
      <p>{t('See where to send your crop and how much you could earn after delivery.')}</p>
      <div className="actions">
        <a className="primary" href="#planner">{t('Sell my crops')} <ArrowRight size={18} /></a>
        <a className="secondary" href="#forecast">{t('Market demand')}</a>
      </div>
    </section>}
    <h2>{t('System status')}</h2>
    <div className="grid" aria-live="polite">
      <Status icon={Server} name="Backend API" resource={health} value="Connected" />
      <Status icon={Database} name="Crop & market data" resource={datasets} value="Ready" />
      <Status icon={BrainCircuit} name="Demand model" resource={model}
        value={model?.data?.available ? 'Ready' : model?.data?.status === 'unloadable' ? 'Load failed' : 'Not trained'} />
    </div>
    <h2>{t('How it works')}</h2>
    <div className="grid steps">
      <a className="card" href="#planner"><Wheat /><h3>{t('Sell my crops')}</h3>
        <p>{t('Enter your crop, weight and harvest date.')}</p></a>
      <a className="card" href="#forecast"><ChartSpline /><h3>{t('Market demand')}</h3>
        <p>{t('Check how much a market may need.')}</p></a>
      <a className="card" href="#allocation"><Route /><h3>{t('Where to sell')}</h3>
        <p>{t('Compare prices and delivery costs.')}</p></a>
    </div>
  </>
}
