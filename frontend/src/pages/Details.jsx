const sections = {
  allocation: ['Market recommendations', 'Compare demand and costs before splitting a harvest.',
    ['Recommended markets', 'Allocated quantity (kg)', 'Market demand (kg)', 'Daily capacity (kg)', 'Expected revenue (₹)', 'Transportation cost (₹)', 'Estimated net revenue (₹)']],
  transport: ['Transport estimates', 'Compare delivery routes and the cost of moving your harvest.',
    ['Market distance (km)', 'Estimated travel time', 'Transportation cost (₹)', 'Total transportation expenditure (₹)']],
  surplus: ['Surplus review', 'Identify unsold produce and how soon it needs a buyer.',
    ['Total harvested (kg)', 'Allocated quantity (kg)', 'Remaining surplus (kg)', 'Remaining shelf life (days)', 'Spoilage risk']],
  buyers: ['Buyer recommendations', 'Find restaurants, wholesalers and processing units that accept your crop.',
    ['Buyer name', 'Accepted crops', 'Available capacity (kg/day)', 'Price (₹/kg)', 'Distance (km)', 'Estimated revenue (₹)']],
}

export function Pending({ id, Icon }) {
  const [title, detail, fields] = sections[id]
  return <section className="card panel">
    <span className="tile"><Icon /></span>
    <h2>{title}</h2><p>{detail}</p>
    <div className="notice">Integration pending. Results will appear when this service is connected.</div>
    <dl>{fields.map(field => <div key={field}><dt>{field}</dt><dd>—</dd></div>)}</dl>
  </section>
}

export function About() {
  return <article className="card panel">
    <div className="eyebrow">Farm2Market</div>
    <h2>AI-powered harvest allocation and surplus prevention</h2>
    <p>When several farms send fresh produce to the same market, supply can exceed demand. Farmers risk lower returns and crops can spoil before another buyer is found.</p>
    <h2>Available tools</h2>
    <p>The planner saves harvest details in this tab. A Random Forest averages estimates from decision trees using market, crop, date and arrivals. Price is reserved for future revenue calculations.</p>
    <p>Training data is synthetic. Estimates illustrate a simulation and cannot establish actual buyer demand or guarantee sales.</p>
    <h2>Planned tools</h2>
    <p>Greedy allocation will select one market at a time within demand and capacity limits. Rule-based surplus management will use remaining shelf life to flag spoilage risk and suggest other buyers.</p>
    <h2>Responsible consumption and production</h2>
    <p>Using land, water and other natural resources efficiently supports SDG 12.2. Reducing post-harvest losses along the supply chain supports SDG 12.3.</p>
  </article>
}
