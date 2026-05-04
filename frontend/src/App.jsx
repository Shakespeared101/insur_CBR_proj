import React, { useState } from 'react'
import { Routes, Route, NavLink } from 'react-router-dom'
import InputForm from './components/InputForm'
import DecisionPage from './components/DecisionPage'
import CaseBasePage from './components/CaseBasePage'

export default function App() {
  const [result, setResult] = useState(null)

  return (
    <div className="app-shell">
      <nav className="topbar">
        <span className="brand">Insurance CBR System</span>
        <NavLink to="/" end className={({ isActive }) => isActive ? 'active' : ''}>
          New Claim
        </NavLink>
        <NavLink to="/cases" className={({ isActive }) => isActive ? 'active' : ''}>
          Case Base
        </NavLink>
        {result && (
          <NavLink to="/decision" className={({ isActive }) => isActive ? 'active' : ''}>
            Decision
          </NavLink>
        )}
      </nav>

      <main className="content">
        <Routes>
          <Route path="/" element={<InputForm onResult={setResult} />} />
          <Route
            path="/decision"
            element={result ? <DecisionPage result={result} /> : <p>No decision yet.</p>}
          />
          <Route path="/cases" element={<CaseBasePage />} />
        </Routes>
      </main>
    </div>
  )
}
