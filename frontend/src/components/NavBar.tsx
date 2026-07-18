import { NavLink } from 'react-router-dom'

export function NavBar() {
  return (
    <nav className="navbar">
      <span className="navbar-title">Portfolio Monitor</span>
      <div className="navbar-links">
        <NavLink to="/" end>
          Dashboard
        </NavLink>
        <NavLink to="/chat">Chat</NavLink>
      </div>
    </nav>
  )
}
