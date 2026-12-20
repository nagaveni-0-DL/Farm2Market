import { useEffect, useRef, useState } from 'react'
import { LocateFixed, MapPin, ChartSpline } from 'lucide-react'
import { Field, Choice } from '../components/Fields'
import { calendar, forecastPayload } from '../utils/forecast'
import { useText, destinationName, errorText } from '../language'
import { references, harvestPayload, storageKey } from '../utils/harvest'
import { base, analyzeHarvest, predict } from '../services/api'

export default function Workspace({ planner, resources, plan, changePlan, onAnalysis }) {
  const t = useText()
  const [locating, setLocating] = useState(false)
  const [locationNote, setLocationNote] = useState('')
  const [forecast, setForecast] = useState({})
  const [form, setForm] = planner ? [plan, changePlan] : [forecast, setForecast]
  const pending = useRef(null)
  useEffect(() => () => pending.current?.abort(), [])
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
  if (model && !model.data?.available) problems.push('Trained demand model unavailable.')
  const blocked = loading || !model || problems.length > 0 || locating
  const mode = form.mode || (form.latitude != null ? 'advanced' : 'district')
  function edit(changes) {
    setForm({ ...form, ...changes })
    setResult(null)
    setError('')
  }
  function approximate(district) {
    const [latitude, longitude] = references[district] || []
    setLocationNote('')
    edit({ district, latitude, longitude, mode: 'district' })
  }
  function locate() {
    const unavailable = 'Location unavailable. Choose a district.'
    if (!navigator.geolocation) return setLocationNote(unavailable)
    const controller = new AbortController()
    pending.current = controller
    setLocating(true)
    setLocationNote('Finding your location…')
    setError('')
    setResult(null)
    function finish(message, coords) {
      if (controller.signal.aborted) return
      pending.current = null
      setLocating(false)
      setLocationNote(message)
      if (coords) edit({ latitude: coords.latitude, longitude: coords.longitude, mode: 'device' })
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => finish('', coords),
      ({ code }) => finish(code === 1 ? 'Location permission denied. Choose a district or allow location access.'
        : code === 3 ? 'Location timed out. Try again or choose a district.' : unavailable),
      { timeout: 10000, maximumAge: 0 })
  }
  function bind(name) {
    return {
      value: form[name] ?? '',
      onChange(event) {
        const value = event.target.value
        if (name === 'district' && mode === 'district') return approximate(value)
        const next = { [name]: value }
        if (['latitude','longitude'].includes(name)) {
          next.mode = 'advanced'
          setLocationNote('')
        }

        edit(next)
      },
    }
  }

  async function submit(event) {
    event.preventDefault()
    const saveOnly = planner && event.nativeEvent.submitter?.value === 'save'
    if (busy || locating || (blocked && !saveOnly)) return
    setError('')
    setResult(null)
    if (planner) {
      if (pending.current) return
      try {
        const payload = harvestPayload(form, crop)
        if (saveOnly) {
          sessionStorage.setItem(storageKey, JSON.stringify(form))
          setResult('Draft saved in this tab.')
          return
        }
        onAnalysis(null)
        setBusy(true)
        const controller = new AbortController()
        pending.current = controller
        const data = await analyzeHarvest(payload, controller.signal)
        if (controller.signal.aborted) return
        onAnalysis(data)
        window.location.hash = 'overview'
      } catch (err) {
        setError(saveOnly && err instanceof DOMException ? 'Browser storage unavailable.' : err.message)
      } finally {
        pending.current = null
        setBusy(false)
      }
      return
    }
    setBusy(true)
    try { setResult(await predict(forecastPayload(form, crop, market))) }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }

  return <section className="card panel">
    {!planner && <span className="tile"><ChartSpline /></span>}
    <h2>{t(planner ? 'What crop are you selling?' : 'Estimate market demand')}</h2>
    {!planner && <p>{t('Enter expected market conditions for one date. Estimates use synthetic training data.')}</p>}
    {blocked && !locating && <div className="notice" role="status">{loading || !model ? t('Checking…') :
      problems.map(t).join(' ') + ' ' + t('Refresh service status above to retry.')}</div>}
    <form noValidate onSubmit={submit}>
      <fieldset disabled={busy || locating}>
        {planner ? <div className="wide crops" role="group" aria-label={t('What crop are you selling?')}>
          {crops.map(c => <button type="button" key={c.crop_id} aria-pressed={form.crop === c.crop_id}
            onClick={() => form.crop !== c.crop_id && edit({ crop: c.crop_id, shelf: c.shelf_life_days })}>
            {t(c.crop_name)}</button>)}
        </div> : <Choice label={t('Crop')} options={crops.map(c => [c.crop_id, t(c.crop_name)])} {...bind('crop')} />}
        {planner ? <Field label={t('How much crop do you have? (kg)')} min="0.0001" step="0.0001" {...bind('quantity')} /> :
          <Choice label={t('Market')} options={markets.map(m => [m.market_id, destinationName(m.market_name,t)])} {...bind('market')} />}
        <Field label={t(planner ? 'When are you harvesting?' : 'Forecast date')} type="date" step="1" {...bind('date')} />
        {planner ? <>
          <Field label={t('How many days will your crop stay fresh?')} disabled={!crop} min="0"
            max={crop?.shelf_life_days} {...bind('shelf')} />
          {crop && <p>{t('Suggested days')} · {crop.shelf_life_days}<br/>{t('Use 0 if no time remains.')}</p>}
          <section className="wide farm">
            <h3><MapPin size={20}/>{t('Where is your farm?')}</h3>
            <p>{t('To estimate delivery costs, Find places to sell sends your location to')} <b>{base}</b>. {t('Save draft keeps your details in this tab.')}</p>
            <div className="location">
              <button className="secondary" type="button" onClick={locate}><LocateFixed size={19}/>{t('Use my current location')}</button>
              <Choice label={t('District')} options={Object.keys(references).map(d => [d,t(d)])} {...bind('district')} />
            </div>
            {locationNote && <p role="status">{t(locationNote)}</p>}
            <p>{t(mode === 'device' ? 'Using device location. Confirm your district above.' :
              mode === 'advanced' ? 'Using entered coordinates. Confirm your district above.' :
              'Choose your district. This uses an approximate location, not your exact farm.')}</p>
            {mode !== 'district' && <button type="button" className="secondary" onClick={() => approximate(form.district)}>{t('Use district estimate')}</button>}
            <details>
              <summary>{t('Advanced Location Settings')}</summary>
              <div className="coordinates">
                <Field label={t('Farm latitude (−90 to 90)')} min="-90" max="90" {...bind('latitude')} />
                <Field label={t('Farm longitude (−180 to 180)')} min="-180" max="180" {...bind('longitude')} />
              </div>
            </details>
          </section>
        </> : <>
          <div>
            <Field label={t('Expected price (₹/kg)')} aria-describedby="price-role" min="0" {...bind('price')} />
            <small id="price-role">{t('Price affects income only.')}</small>
          </div>
          <Field label={t('Expected market arrivals (kg)')} min="0" {...bind('arrivals')} />
          <p>{[market?.district, calendar(form.date)?.season].filter(Boolean).map(t).join(' · ')}</p>
        </>}
      </fieldset>
      <button className="primary" disabled={blocked || busy}>
        {t(planner ? (busy ? 'Analyzing…' : 'Find places to sell') : busy ? 'Estimating…' : 'Estimate demand')}
      </button>
      {planner && <button className="secondary" disabled={loading || locating || busy || !crops.length} value="save">{t('Save draft')}</button>}
      {planner && <button className="secondary" disabled={busy || locating} type="button" onClick={() => {
        try { sessionStorage.removeItem(storageKey) } catch { setError('Browser storage unavailable.'); return }
        setForm({}); setResult(null); setError(''); setLocationNote('')
      }}>{t('Clear harvest')}</button>}
    </form>
    {busy && <div role="status" className="success">{t(planner ? 'Checking markets and buyers…' : 'Estimating…')}</div>}
    {error && <div className="notice" role="alert">{errorText(error,t)}</div>}
    {result !== null && <div className="success" role="status">{planner ? t(result) :
      <><strong>{result.toLocaleString('en-IN', { maximumFractionDigits: 3 })} {t('kg')}</strong> {t('Estimated demand based on synthetic training data.')}</>}</div>}
  </section>
}
