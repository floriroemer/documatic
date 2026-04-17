import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { docData } from '../data/docData';

export default function Sidebar({ onCloseMobile }) {
  const location = useLocation();
  const moduleNames = Object.keys(docData.modules || {}).sort();

  function isActive(path) {
    return location.pathname === path;
  }

  function handleLinkClick() {
    onCloseMobile?.();
  }

  return (
    <nav className="h-full py-4 px-3">
      {/* Project name */}
      <div className="px-3 mb-4">
        <Link
          to="/"
          className="font-semibold text-gray-900 dark:text-white hover:text-primary-600 dark:hover:text-primary-400 transition-colors"
          onClick={handleLinkClick}
        >
          {docData.project_name}
        </Link>
        {docData.version && (
          <span className="ml-2 text-xs text-gray-400">v{docData.version}</span>
        )}
      </div>

      {/* Quick links */}
      <div className="mb-4">
        <div className="px-3 mb-1">
          <Link
            to="/"
            className={`sidebar-link ${isActive('/') ? 'active' : ''}`}
            onClick={handleLinkClick}
          >
            Home
          </Link>
          <Link
            to="/modules"
            className={`sidebar-link ${isActive('/modules') ? 'active' : ''}`}
            onClick={handleLinkClick}
          >
            All Modules
          </Link>
          <Link
            to="/search"
            className={`sidebar-link ${isActive('/search') ? 'active' : ''}`}
            onClick={handleLinkClick}
          >
            Search
          </Link>
        </div>
      </div>

      {/* Module tree */}
      {moduleNames.length > 0 && (
        <div>
          <div className="px-3 mb-2 text-xs font-semibold text-gray-400 dark:text-gray-500 uppercase tracking-wider">
            Modules
          </div>
          <div className="px-3 space-y-0.5">
            {moduleNames.map((name) => {
              const mod = docData.modules[name];
              const modulePath = `/modules/${encodeURIComponent(name)}`;
              const isModuleActive = location.pathname === modulePath;
              const isClassActive = (cls) => location.pathname === `/classes/${encodeURIComponent(cls.qualname)}`;
              const isFuncActive = (fn) => location.pathname === `/functions/${encodeURIComponent(fn.qualname)}`;

              return (
                <div key={name}>
                  <Link
                    to={modulePath}
                    className={`sidebar-link font-mono text-sm ${isModuleActive ? 'active' : ''}`}
                    onClick={handleLinkClick}
                  >
                    {name}
                  </Link>

                  {/* Expanded children when module is active */}
                  {isModuleActive && (
                    <div className="ml-3 space-y-0.5 mt-0.5">
                      {(mod.classes || []).filter(c => c.visibility === 'public').map((cls) => (
                        <Link
                          key={cls.qualname}
                          to={`/classes/${encodeURIComponent(cls.qualname)}`}
                          className={`sidebar-link font-mono text-xs ${isClassActive(cls) ? 'active' : ''}`}
                          onClick={handleLinkClick}
                        >
                          <span className="text-emerald-500 mr-1">C</span>
                          {cls.name}
                        </Link>
                      ))}
                      {(mod.functions || []).filter(f => f.visibility === 'public').map((fn) => (
                        <Link
                          key={fn.qualname}
                          to={`/functions/${encodeURIComponent(fn.qualname)}`}
                          className={`sidebar-link font-mono text-xs ${isFuncActive(fn) ? 'active' : ''}`}
                          onClick={handleLinkClick}
                        >
                          <span className="text-primary-500 mr-1">F</span>
                          {fn.name}
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </nav>
  );
}