import { useText, destinationName } from '../language'
import { Bars, Metrics, Table } from '../components/Results'
import { destinations, money, num, recovery } from '../utils/harvest'

function Exclusions({ rows }) {
  if (!rows.length) return null
  return <details className="card">
    <summary>Excluded destinations ({rows.length})</summary>
    {rows.map(row => <p key={row.market_id || row.buyer_id}>
      <b>{row.market_id || row.buyer_name}</b> · {row.reasons.map(r => r.replaceAll('_', ' ')).join(', ')}
      {row.missing && ' (' + row.missing.join(', ') + ')'}
    </p>)}
  </details>
}

function Markets({ data }) {
  const { greedy, fixed, market_inputs: inputs } = data
  const markets = destinations(data)
  const shipped = markets.filter(m => m.shipment?.allocated_kg > 0)
  return <>
    <p>Greedy fills higher-ranked destinations first. Fixed divides the harvest evenly before applying limits. Neither guarantees the highest possible return.</p>
    <div className="pair">
      <Bars title="Primary allocation" format={n => num(n) + ' kg'} limit={greedy.harvest_kg}
        rows={[['Greedy', greedy.total_allocated_kg], ['Fixed', fixed.total_allocated_kg]]} />
      {shipped.length > 0 && <Bars title="Largest market shipments" format={n => num(n) + ' kg'}
        rows={shipped.slice().sort((a,b) => b.shipment.allocated_kg - a.shipment.allocated_kg)
          .slice(0, 5).map(m => [m.name, m.shipment.allocated_kg])} />}
    </div>
    <Table title="Primary strategies" columns={['Strategy', 'Allocated (kg)', 'Surplus (kg)', 'Transport (₹)', 'Net (₹)']}
      rows={[greedy, fixed].map(s => [s.strategy, num(s.total_allocated_kg), num(s.unallocated_kg),
        num(s.total_transport_cost), num(s.total_net_revenue)])} />
    <Table title={markets.length + ' eligible markets · ' + shipped.length + ' allocated'}
      columns={['Rank · Market', 'Forecast (kg)', 'Capacity (kg)', 'Allocated (kg)', '₹/kg', 'Score', 'Net (₹)']}
      rows={markets.map((m, i) => [<>{i+1}. {m.name}<small>{m.market_id} · {inputs[m.market_id].sample_count} historical samples</small></>,
        num(inputs[m.market_id].predicted_demand_kg), num(m.capacity_kg),
        m.shipment ? num(m.shipment.allocated_kg) : 'Eligible only', num(m.price_per_kg),
        num(m.ranking_score), num(m.shipment?.net_revenue)])}
      empty={data.status === 'estimates_unavailable' ? 'No earlier estimates available.' : 'No eligible markets.'} />
    <Exclusions rows={data.excluded_markets} />
  </>
}

function Buyers({ data }) {
  const s = data.surplus
  if (!s.initial_surplus_kg) return <p>No surplus. Buyer matching was unnecessary.</p>
  return <>
    <p>All eligible buyers accept {data.harvest.crop_name}. Listed capacities are daily assumptions. Only rows with an allocation contribute to revenue.</p>
    <Table title={s.eligible_buyer_count + ' eligible buyers · ' + s.allocations.length + ' allocated'}
      columns={['Rank · Buyer', 'Capacity (kg)', 'Allocated (kg)', '₹/kg', 'Distance (km)', 'Freight (₹)', 'Freshness (0–1)', 'Net (₹)']}
      rows={destinations(data, true).map((b, i) => [
        <>{i+1}. {b.name}<small>{b.type} · {b.district} · {data.harvest.crop_name}</small></>,
        num(b.capacity_kg), b.shipment ? num(b.shipment.allocated_kg) : 'Eligible only',
        num(b.price_per_kg), num(b.distance_km), num(b.shipment?.transport_cost),
        num(b.freshness_score), num(b.shipment?.net_revenue)])} empty="No eligible buyers." />
    <Exclusions rows={s.excluded_buyers} />
  </>
}


function Recommendations({ data, buyers, t, kg }) {
  const rows = destinations(data, buyers).filter(d => d.shipment)
  return <>
    {buyers && <p className="buyer-note">{t('These are simulated buyers. No purchase agreements have been made.')}</p>}
    {!rows.length && <p className="notice">{t(buyers && !data.surplus.initial_surplus_kg ?
      'No crops left after markets. No other buyers needed.' : buyers ? 'No other buyer recommended.' : 'No market recommended.')}</p>}
    <div className="pair">{rows.map(d => {
      const s = d.shipment
      return <article key={d.market_id || d.buyer_id} className="card shipment">
        <small>{t(d.type)} · {t(d.district)}</small>
        <h3>{destinationName(d.name,t)}</h3>
        <div className="send"><span>{t('Recommended quantity')}</span><strong>{kg(s.allocated_kg)}</strong></div>
        <dl>{[
          ['Expected price', money(d.price_per_kg) + '/' + t('kg')],
          ['Expected selling income', money(s.gross_revenue)],
          ['Estimated delivery cost', money(s.transport_cost)],
          ['Expected earnings after delivery', money(s.net_revenue)],
          ['Approximate distance', num(d.distance_km) + ' ' + t('km')],
          ['Estimated travel time', num(d.travel_time_hours) + ' ' + t('hours')],
        ].map(([label,value]) => <div key={label}><dt>{t(label)}</dt><dd>{value}</dd></div>)}</dl>
      </article>
    })}</div>
    <details className="card"><summary>{t('Technical details (English)')}</summary>
      <div lang="en" className="report">{buyers ? <Buyers data={data}/> : <>
        <p>Market ranking weights · earnings after freight 40%, demand 25%, freshness 20%, capacity 15%.</p>
        <Markets data={data}/>
      </>}</div>
    </details>
  </>
}

function OverviewResults({ data, kg, t }) {
  const c = data.combined_summary
  const amounts = [
    ['Total crop available', kg(c.harvest_kg), '#planner'],
    ['Recommended for markets', kg(c.primary_allocated_kg), '#allocation'],
    ['Recommended for other buyers', kg(c.buyer_allocated_kg), '#buyers'],
    ['Remaining unsold crop', kg(c.final_unallocated_kg), '#surplus'],
  ]
  const returns = [
    ['Expected selling income', c.combined_gross_revenue],
    ['Estimated delivery costs', c.combined_transport_cost],
    ['Expected earnings after delivery', c.combined_net_revenue],
  ]
  return <>
    <Metrics items={[...amounts,...returns.map(([label,n]) => [label,money(n)])].map(([label,...rest]) => [t(label),...rest])}/>
    <div className="actions">
      <a className="primary" href="#allocation">{t('Where to sell')} →</a>
      <a className="secondary" href="#transport">{t('Delivery costs')}</a>
    </div>
    <div className="pair">
      <Bars title={t('Where the harvest goes')} limit={c.harvest_kg} format={kg} rows={[
        [t('Market'), c.primary_allocated_kg], [t('Other buyers'), c.buyer_allocated_kg],
        [t('Remaining unsold crop'), c.final_unallocated_kg],
      ]} />
      <Bars title={t('Estimated returns')} format={money} rows={returns.map(([label,n]) => [t(label),n])}/>
    </div>
  </>
}

function Transport({ data, t }) {
  const routes = [...destinations(data), ...destinations(data, true)].filter(d => d.shipment?.allocated_kg > 0)
  return <>
    <Metrics items={[
      [t('Market freight'), money(data.greedy.total_transport_cost)],
      [t('Buyer freight'), money(data.surplus.total_transport_cost)],
      [t('Total estimated freight'), money(data.combined_summary.combined_transport_cost)],
    ]} />
    <p>{t('Distances are straight-line estimates. Roads, traffic and delivery times may vary.')}</p>
    <Table title={t('Recommended deliveries')} columns={['Destination', 'Type', 'Load (kg)', 'Distance (km)', 'Time (h)', '₹/kg/km', 'Cost (₹)', 'Freshness (0–1)'].map(t)}
      rows={routes.map(d => [destinationName(d.name,t), t(d.type), num(d.shipment.allocated_kg), num(d.distance_km), num(d.travel_time_hours),
        num(d.rate), num(d.shipment.transport_cost), num(d.freshness_score)])}
      empty={t('No shipments recommended.')} />
  </>
}

function Surplus({ data, t, kg }) {
  const s = data.surplus
  const final = data.combined_summary.final_unallocated_kg
  return <>
    <Metrics items={[
      [t('Left after markets'), kg(s.initial_surplus_kg)], [t('Spoilage risk'), t(s.spoilage_risk)],
      [t('Remaining shelf life'), num(s.remaining_shelf_life_days) + ' ' + t('days')],
      [t('Other buyers may take'), kg(s.allocated_kg)], [t('Recovery'), t(recovery(s))], [t('Without a buyer'), kg(final)],
    ]} />
    <p>{t('Risk refers to crops left after markets. Days of freshness cannot guarantee food safety.')}</p>
    {s.initial_surplus_kg > 0 && <Bars title={t('Leftover crops')} format={kg} limit={s.initial_surplus_kg}
      rows={[[t('Buyer allocation'), s.allocated_kg], [t('Still unallocated'), final]]} />}
    <a className="secondary" href="#buyers">{t('Other buyers')} →</a>
  </>
}


const views = { overview: OverviewResults, allocation: Recommendations, transport: Transport, surplus: Surplus, buyers: Recommendations }

export default function Analysis({ data, id, Icon }) {
  const t = useText()
  const kg = n => num(n) + ' ' + t('kg')
  if (!data) return <section className="card panel">
    <span className="tile"><Icon /></span><h2>{t('No harvest analyzed yet')}</h2>
    <p>{t('See where to send your crop and how much you could earn after delivery.')}</p>
    <div className="actions"><a className="primary" href="#planner">{t('Sell my crops')} →</a></div>
  </section>
  const View = views[id]
  const { harvest, surplus, combined_summary: c } = data
  return <div className={`report ${id}`}>
    <div className="harvest-head">
      <div><div className="eyebrow">{t('Simulated estimate')} · {harvest.harvest_date}</div>
        <h2>{t(harvest.crop_name)} · {t(harvest.farm.district)}</h2>
        <p role="status">{c.final_unallocated_kg ? kg(c.final_unallocated_kg) + ' ' + t('without a buyer') :
          t(surplus.initial_surplus_kg ? 'Other buyers could take all leftovers' : 'Markets could take the entire crop')}</p>
      </div>
      <a className="secondary" href="#planner">{t('Edit harvest')}</a>
    </div>
    <p className="estimate">{t('Estimates only. No sales are confirmed. Only delivery costs have been deducted. Growing and other expenses still need to be paid.')}</p>
    <View data={data} buyers={id === 'buyers'} kg={kg} t={t}/>
    <details className="card"><summary>{t('Assumptions and limitations (English)')}</summary>
      {[...data.warnings, ...surplus.assumptions.limitations].map(note => <p lang="en" key={note}>{note}</p>)}
      <details lang="en"><summary>Complete API response (includes farm location)</summary><pre>{JSON.stringify(data,null,2)}</pre></details>
    </details>
  </div>
}
