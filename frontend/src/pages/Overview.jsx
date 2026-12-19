import { ArrowRight, Sprout, Server, Database, BrainCircuit, Wheat, ChartSpline, Route } from 'lucide-react'

function Status({ icon: Icon, name, resource, value }) {
  const text = !resource ? 'Checking…' : resource.error ? 'Unavailable' : value
  return <article className="status card">
    <span className="tile"><Icon /></span>
    <div><small>{name}</small>
      <strong className={!resource ? '' : resource.error || value !== 'Ready' && value !== 'Connected' ? 'wait' : 'ok'}>{text}</strong>
    </div>
  </article>
}

export default function Overview({ resources }) {
  const { health, crops, markets, 'model/status': model } = resources
  const datasets = crops && markets && { error: crops.error || markets.error }
  return <>
    <section className="hero">
      <div className="eyebrow"><Sprout size={18} /> Farm2Market</div>
      <h2>Plan your harvest.<br /><em>Reduce waste.</em></h2>
      <p>Use AI demand forecasts to plan where to sell your produce and prevent surplus.</p>
      <div className="actions">
        <a className="primary" href="#planner">Plan a harvest <ArrowRight size={18} /></a>
        <a className="secondary" href="#forecast">View forecast</a>
      </div>
    </section>
    <h2>System status</h2>
    <div className="grid" aria-live="polite">
      <Status icon={Server} name="Backend API" resource={health} value="Connected" />
      <Status icon={Database} name="Crop & market data" resource={datasets} value="Ready" />
      <Status icon={BrainCircuit} name="Demand model" resource={model}
        value={model?.data?.available ? 'Ready' : model?.data?.status === 'unloadable' ? 'Load failed' : 'Not trained'} />
    </div>
    <h2>How it works</h2>
    <div className="grid steps">
      <a className="card" href="#planner"><Wheat /><h3>Record your harvest</h3>
        <p>Enter your crop, quantity and shelf life. A short selling window can leave fresh produce unsold.</p></a>
      <a className="card" href="#forecast"><ChartSpline /><h3>Estimate demand</h3>
        <p>A Random Forest model uses the crop, market, season and expected arrivals to estimate demand.</p></a>
      <a className="card" href="#allocation"><Route /><h3>Choose markets</h3>
        <p>Planned recommendations will balance market demand, capacity and transport costs.</p></a>
    </div>
  </>
}
