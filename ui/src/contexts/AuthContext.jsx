import { createContext, useState, useEffect, useContext } from 'react';

const AuthContext = createContext();
const AUTH_USERNAME_STORAGE_KEY = 'auth_username';

function resolveUsername(user) {
  if (!user || typeof user !== 'object') return '';
  return (
    user.username ||
    user.email ||
    user.mail ||
    user.userPrincipalName ||
    user.preferred_username ||
    ''
  );
}

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Check session via backend. Use an absolute URL if needed, but since it's proxying we hit relative path.
    fetch('/api/auth/me')
      .then((res) => {
        if (!res.ok) throw new Error("Not authenticated");
        return res.json();
      })
      .then((data) => {
        setUser(data);
        const username = resolveUsername(data);
        if (username) {
          window.sessionStorage.setItem(AUTH_USERNAME_STORAGE_KEY, username);
        }
      })
      .catch((err) => {
        setUser(null);
        window.sessionStorage.removeItem(AUTH_USERNAME_STORAGE_KEY);
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  const logout = () => {
    // Redirects browser to logout endpoint which destroys session & redirects.
    window.sessionStorage.removeItem(AUTH_USERNAME_STORAGE_KEY);
    window.location.href = '/api/auth/logout';
  };

  return (
    <AuthContext.Provider value={{ user, loading, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
