import React from 'react';
import { Link } from 'react-router-dom';
import { docData } from '../data/docData';

export default function Home() {
  const moduleNames = Object.keys(docData.modules || {});
  const classNames = Object.keys(docData.classes || {});
  const funcNames = Object.keys(docData.functions || {});

  return (
    <div className="prose-doc">
      {/* Hero section */}
      <div className="mb-12">
        <h1 className="!text-4xl !font-bold !mb-3 !border-0 !pb-0">
          {docData.project_name}
        </h1>
        {docData.project_description && (
          <p className="text-lg text-gray-600 dark:text-gray-400 !mb-2">
            {docData.project_description}
          </p>
        )}
        <div className="flex items-center gap-3 mt-4">
          {docData.version && (
            <span className="badge-blue">v{docData.version}</span>
          )}
          {docData.project_author && (
            <span className="badge-gray">by {docData.project_author}</span>
          )}
          {docData.project_url && (
            <a
              href={docData.project_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm text-primary-600 dark:text-primary-400 hover:underline"
            >
              View on GitHub →
            </a>
          )}
        </div>
      </div>

      {/* Stats cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-12">
        <Link to="/modules" className="card-hover p-5 group">
          <div className="text-3xl font-bold text-primary-600 dark:text-primary-400 mb-1">
            {moduleNames.length}
          </div>
          <div className="text-sm text-gray-500 dark:text-gray-400 group-hover:text-gray-700 dark:group-hover:text-gray-300 transition-colors">
            Modules
          </div>
        </Link>
        <div className="card p-5">
          <div className="text-3xl font-bold text-emerald-600 dark:text-emerald-400 mb-1">
            {classNames.length}
          </div>
          <div className="text-sm text-gray-500 dark:text-gray-400">
            Classes
          </div>
        </div>
        <div className="card p-5">
          <div className="text-3xl font-bold text-amber-600 dark:text-amber-400 mb-1">
            {funcNames.length}
          </div>
          <div className="text-sm text-gray-500 dark:text-gray-400">
            Functions
          </div>
        </div>
      </div>

      {/* Quick links */}
      <div className="mb-12">
        <h2 className="!text-xl !font-semibold !mt-0 !mb-4 !border-0 !pb-0">
          Quick Navigation
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Link
            to="/modules"
            className="card-hover p-4 flex items-center gap-3"
          >
            <div className="w-10 h-10 rounded-lg bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center shrink-0">
              <svg className="w-5 h-5 text-primary-600 dark:text-primary-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
              </svg>
            </div>
            <div>
              <div className="font-medium text-gray-900 dark:text-white">All Modules</div>
              <div className="text-sm text-gray-500 dark:text-gray-400">Browse package modules</div>
            </div>
          </Link>
          <Link
            to="/search"
            className="card-hover p-4 flex items-center gap-3"
          >
            <div className="w-10 h-10 rounded-lg bg-emerald-100 dark:bg-emerald-900/30 flex items-center justify-center shrink-0">
              <svg className="w-5 h-5 text-emerald-600 dark:text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
              </svg>
            </div>
            <div>
              <div className="font-medium text-gray-900 dark:text-white">Search</div>
              <div className="text-sm text-gray-500 dark:text-gray-400">Find classes, functions, modules</div>
            </div>
          </Link>
        </div>
      </div>

      {/* Module list */}
      {moduleNames.length > 0 && (
        <div>
          <h2 className="!text-xl !font-semibold !mt-0 !mb-4 !border-0 !pb-0">
            Modules
          </h2>
          <div className="space-y-2">
            {moduleNames.map((name) => {
              const mod = docData.modules[name];
              return (
                <Link
                  key={name}
                  to={`/modules/${encodeURIComponent(name)}`}
                  className="card-hover p-4 flex items-center justify-between group"
                >
                  <div>
                    <div className="font-mono font-medium text-gray-900 dark:text-white group-hover:text-primary-600 dark:group-hover:text-primary-400 transition-colors">
                      {name}
                    </div>
                    {mod.docstring?.summary && (
                      <div className="text-sm text-gray-500 dark:text-gray-400 mt-0.5 line-clamp-1">
                        {mod.docstring.summary}
                      </div>
                    )}
                  </div>
                  <svg className="w-4 h-4 text-gray-400 group-hover:text-primary-500 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                  </svg>
                </Link>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}