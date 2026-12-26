import { useEffect, useState } from 'react'

import { api } from './api.js'
import Brand from './Brand.jsx'
import Hero from './Hero.jsx'
import Login from './Login.jsx'
import Register from './Register.jsx'

// The top bar of the signed-out site has only these two. The homepage is reached through the Crate name, top left.
const TABS = [
  ['signin', 'Sign in'],
  ['register', 'Register'],
]
const PAGES = ['', 'signin', 'register']
// The signed-out site: a bar on top, and the chosen page below it.
export default function Landing({ page, onSignedIn }) {
  // false when the server has closed sign-up: then there is no Register, and admins create the accounts
  const [signUp, setSignUp] = useState(true)

  useEffect(() => {
    api('/auth/config')
      .then((config) => setSignUp(config.allow_signup !== false))
      .catch(() => {}) // the server refuses a sign-up it does not allow anyway
  }, [])

  const shown = PAGES.includes(page) ? page : ''
  const active = shown === 'register' && !signUp ? 'signin' : shown

  return (
    <>
      <header className="topbar">
        <Brand href="#/" />
        <nav className="end">
          {TABS.filter(([key]) => key !== 'register' || signUp).map(([key, label]) => (
            <a key={label} href={`#/${key}`} aria-current={active === key ? 'page' : undefined}>
              {label}
            </a>
          ))}
        </nav>
      </header>

      {active === 'signin' && (
        <div className="form-page">
          <Login onSignedIn={onSignedIn} signUp={signUp} />
        </div>
      )}
      {active === 'register' && (
        <div className="form-page">
          <Register onSignedIn={onSignedIn} />
        </div>
      )}
      {active === '' && (
        <Hero>
          {signUp && (
            <a className="button" href="#/register">
              Create an account
            </a>
          )}
          <a className="button ghost" href="#/signin">
            Sign in
          </a>
        </Hero>
      )}
    </>
  )
}
