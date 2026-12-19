import { useState } from 'react'
import { Wheat, ChartSpline } from 'lucide-react'
import { Field, Choice } from '../components/Fields'
import { calendar, forecastPayload } from '../utils/forecast'
import { predict } from '../services/api'

const districts = ['Kolar', 'Bengaluru', 'Mysuru', 'Tumakuru', 'Chikkaballapur']
const storageKey = 'farm2market.harvest'

function savedPlan() {
  try { return JSON.parse(sessionStorage.getItem(storageKey)) || {} }
  catch { return {} }
}

export default function Workspace({ planner, resources }) {
  const [form, setForm] = useState(() => planner ? savedPlan() : {})
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const crops = resources.crops?.data || []
  const markets = resources.markets?.data || []
  const model = resources['model/status']
  const crop = crops.find(item => item.crop_id === form.crop)
  const market = markets.find(item => item.market_id === form.market)
  const loading = !resources.crops || (!planner && (!model || !resources.markets))
  const problems = []
  if (resources.crops?.error) problems.push('Crop catalogue unavailable.')
  if (!planner && resources.markets?.error) problems.push('Market catalogue unavailable.')
  if (!planner && model && !model.data?.available) {
    problems.push(model.error ? 'Model status unavailable.' : model.data.status === 'unloadable'
      ? 'The demand model could not be loaded.' : 'Trained demand model unavailable.')
  }
  const blocked = loading || problems.length > 0
  function bind(name) {
    return {
      value: form[name] ?? '',
      onChange(event) {
        const value = event.target.value
        const next = { ...form, [name]: value }
        if (planner && name === 'crop') {
          next.shelf = crops.find(item => item.crop_id === value)?.shelf_life_days ?? ''
        }
        setForm(next)
        setResult(null)
        setError('')
      },
    }
  }

  async function submit(event) {
    event.preventDefault()
    if (blocked || busy) return
    setError('')
    setResult(null)
    if (planner) {
      if (!crop || !calendar(form.date) || +form.quantity <= 0) {
        setError('Choose a valid crop and date, and enter a positive harvest quantity.')
        return
      }
      try {
        sessionStorage.setItem(storageKey, JSON.stringify(form))
        setResult('Harvest saved in this tab. Allocation is pending integration.')
      } catch { setError('Browser storage is unavailable. Keep this page open.') }
      return
    }
    setBusy(true)
    try { setResult(await predict(forecastPayload(form, crop, market))) }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }

  return <section className="card panel">
    <span className="tile">{planner ? <Wheat /> : <ChartSpline />}</span>
    <h2>{planner ? 'Harvest details' : 'Estimate market demand'}</h2>
    <p>{planner ? 'Save one harvest in this browser tab. Farm coordinates stay on this device.'
      : 'Enter expected market conditions for one date. Estimates use synthetic training data.'}</p>
    {blocked && <div className="notice" role="status">{loading ? 'Checking availability…' :
      problems.join(' ') + ' Refresh service status above to retry.'}</div>}
    <form onSubmit={submit}>
      <fieldset disabled={busy}>
        <Choice label="Crop" options={crops.map(c => [c.crop_id, c.crop_name])} {...bind('crop')} />
        {planner ? <Field label="Harvest quantity (kg)" min="0.001" {...bind('quantity')} /> :
          <Choice label="Market" options={markets.map(m => [m.market_id, m.market_name])} {...bind('market')} />}
        <Field label={planner ? 'Harvest date' : 'Forecast date'} type="date" step="1" {...bind('date')} />
        {planner ? <>
          <Choice label="District" options={districts.map(d => [d, d])} {...bind('district')} />
          <Field label="Farm latitude (−90 to 90)" min="-90" max="90" {...bind('latitude')} />
          <Field label="Farm longitude (−180 to 180)" min="-180" max="180" {...bind('longitude')} />
          <Field label="Remaining shelf life (days)" disabled={!crop} min="1" step="1"
            max={crop?.shelf_life_days} {...bind('shelf')} />
          {crop && <p>Default shelf life for {crop.crop_name} is {crop.shelf_life_days} days.</p>}
        </> : <>
          <div>
            <Field label="Expected price (₹/kg) · Revenue only" aria-describedby="price-role" min="0" {...bind('price')} />
            <small id="price-role">Required for future revenue calculations. Price does not affect demand estimates.</small>
          </div>
          <Field label="Expected market arrivals (kg)" min="0" {...bind('arrivals')} />
          <p>{[market?.district, calendar(form.date)?.season].filter(Boolean).join(' · ')}</p>
        </>}
      </fieldset>
      <button className="primary" disabled={blocked || busy}>
        {planner ? 'Save harvest' : busy ? 'Estimating…' : 'Estimate demand'}
      </button>
      {planner && <button className="secondary" type="button" onClick={() => {
        try { sessionStorage.removeItem(storageKey) } catch { setError('Storage unavailable.'); return }
        setForm({}); setResult(null); setError('')
      }}>Clear harvest</button>}
    </form>
    {error && <div className="notice" role="alert">{error}</div>}
    {result !== null && <div className="success" role="status">{planner ? result :
      <><strong>{result.toLocaleString('en-IN', { maximumFractionDigits: 3 })} kg</strong> Estimated demand based on synthetic training data.</>}</div>}
  </section>
}
