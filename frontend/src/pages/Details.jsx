export function About() {
  return <article className="card panel">
    <div className="eyebrow">Farm2Market</div>
    <h2>AI-powered harvest allocation and surplus prevention</h2>
    <p>When several farms send fresh produce to the same market, supply can exceed demand. Farmers risk lower returns and crops can spoil before another buyer is found.</p>
    <h2>Available tools</h2>
    <p>The planner saves harvest details in this tab. A Random Forest averages estimates from decision trees using market, crop, date and arrivals. Price affects revenue only.</p>
    <p>Training data is synthetic. Estimates illustrate a simulation and cannot establish actual buyer demand or guarantee sales.</p>
    <h2>Market and buyer matching</h2>
    <p>Greedy allocation selects one market at a time within demand and capacity limits. Rule-based surplus management uses remaining shelf life to flag spoilage risk and suggest other buyers.</p>
    <h2>Responsible consumption and production</h2>
    <p>Using land, water and other natural resources efficiently supports SDG 12.2. Reducing post-harvest losses along the supply chain supports SDG 12.3.</p>
  </article>
}
