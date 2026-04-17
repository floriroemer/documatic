import React, { useMemo, useState, useEffect, useRef } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { docData } from '../data/docData';
import FlexSearch from 'flexsearch';

export default function Search() {
  const [searchParams, setSearchParams] = useSearchParams();
  const query = searchParams.get('q') || '';
  const [results, setResults] = useState([]);
  const indexRef = useRef(null);

  // Build the FlexSearch index
  useEffect(() => {
    const index = new FlexSearch.Document({
      document: {
        id: 'key',
        index: ['name', 'summary', 'description'],
        store: ['type', 'name', 'qualname', 'summary'],
      },
      tokenize: 'forward',
      resolution: 9,
    });

    // Index modules
    Object.entries(docData.modules || {}).forEach(([key, mod]) => {
      index.add({
        key: `module:${key}`,
        type: 'module',
        name: key,
        qualname: key,
        summary: mod.docstring?.summary || '',
        description: mod.docstring?.description || '',
      });
    });

    // Index classes
    Object.entries(docData.classes || {}).forEach(([key, cls]) => {
      index.add({
        key: `class:${key}`,
        type: 'class',
        name: cls.name,
        qualname: key,
        summary: cls.docstring?.summary || '',
        description: cls.docstring?.description || '',
      });
    });

    // Index functions
    Object.entries(docData.functions || {}).forEach(([key, fn]) => {
      index.add({
        key: `function:${key}`,
        type: 'function',
        name: fn.name,
        qualname: key,
        summary: fn.docstring?.summary || '',
        description: fn.docstring?.description || '',
      });
    });

    indexRef.current = index;
  }, []);

  // Search when query changes
  useEffect(() => {
    if (!query || !indexRef.current) {
      setResults([]);
      return;
    }

    const index = indexRef.current;
    const found = new Map();

    for (const field of ['name', 'summary', 'description']) {
      const searchResults = index.search(query, { field, limit: 50, enrich: true });
      for (const result of searchResults) {
        for (const item of result.result) {
          if (!found.has(item.id)) {
            found.set(item.id, item.doc);
          }
        }
      }
    }

    setResults(Array.from(found.values()));
  }, [query]);

  function getTypeLink(type, qualname) {
    if (type === 'module') return `/modules/${encodeURIComponent(qualname)}`;
    if (type === 'class') return `/classes/${encodeURIComponent(qualname)}`;
    if (type === 'function') return `/functions/${encodeURIComponent(qualname)}`;
    return '#';
  }

  function getTypeBadge(type) {
    switch (type) {
      case 'module': return 'badge-amber';
      case 'class': return 'badge-green';
      case 'function': return 'badge-blue';
      default: return 'badge-gray';
    }
  }

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-3xl font-bold tracking-tight mb-2">Search</h1>
        <p className="text-gray-500 dark:text-gray-400">
          Search across all modules, classes, and functions.
        </p>
      </div>

      <div className="mb-6">
        <input
          type="text"
          value={query}
          onChange={(e) => setSearchParams({ q: e.target.value })}
          placeholder="Type to search..."
          className="w-full px-4 py-3 rounded-lg border border-gray-200 dark:border-gray-700 bg-white dark:bg-surface-900 text-gray-900 dark:text-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
          autoFocus
        />
      </div>

      {query && results.length === 0 && (
        <div className="card p-12 text-center">
          <div className="text-gray-400 dark:text-gray-600 mb-2">
            <svg className="w-12 h-12 mx-auto" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
          </div>
          <p className="text-gray-500 dark:text-gray-400">No results found for "{query}"</p>
        </div>
      )}

      {results.length > 0 && (
        <div className="space-y-2">
          <p className="text-sm text-gray-500 dark:text-gray-400 mb-4">
            {results.length} result{results.length !== 1 ? 's' : ''} found
          </p>
          {results.map((item) => (
            <Link
              key={`${item.type}:${item.qualname}`}
              to={getTypeLink(item.type, item.qualname)}
              className="card-hover p-4 flex items-start gap-3 group"
            >
              <span className={getTypeBadge(item.type)}>{item.type}</span>
              <div className="min-w-0 flex-1">
                <div className="font-mono font-medium text-gray-900 dark:text-white group-hover:text-primary-600 dark:group-hover:text-primary-400 transition-colors">
                  {item.qualname}
                </div>
                {item.summary && (
                  <p className="text-sm text-gray-500 dark:text-gray-400 mt-0.5 line-clamp-2">
                    {item.summary}
                  </p>
                )}
              </div>
              <svg className="w-4 h-4 text-gray-400 group-hover:text-primary-500 shrink-0 mt-1" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
              </svg>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}