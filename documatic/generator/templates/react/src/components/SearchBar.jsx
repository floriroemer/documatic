import React, { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { docData } from '../data/docData';
import FlexSearch from 'flexsearch';

export default function SearchBar() {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState([]);
  const [isOpen, setIsOpen] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState(-1);
  const inputRef = useRef(null);
  const containerRef = useRef(null);
  const indexRef = useRef(null);

  // Build index once
  useEffect(() => {
    const index = new FlexSearch.Document({
      document: {
        id: 'key',
        index: ['name', 'summary'],
        store: ['type', 'name', 'qualname', 'summary'],
      },
      tokenize: 'forward',
      resolution: 9,
    });

    Object.entries(docData.modules || {}).forEach(([key, mod]) => {
      index.add({
        key: `module:${key}`,
        type: 'module',
        name: key,
        qualname: key,
        summary: mod.docstring?.summary || '',
      });
    });

    Object.entries(docData.classes || {}).forEach(([key, cls]) => {
      index.add({
        key: `class:${key}`,
        type: 'class',
        name: cls.name,
        qualname: key,
        summary: cls.docstring?.summary || '',
      });
    });

    Object.entries(docData.functions || {}).forEach(([key, fn]) => {
      index.add({
        key: `function:${key}`,
        type: 'function',
        name: fn.name,
        qualname: key,
        summary: fn.docstring?.summary || '',
      });
    });

    indexRef.current = index;
  }, []);

  // Search
  useEffect(() => {
    if (!query.trim() || !indexRef.current) {
      setResults([]);
      setIsOpen(false);
      return;
    }

    const index = indexRef.current;
    const found = new Map();

    for (const field of ['name', 'summary']) {
      const searchResults = index.search(query, { field, limit: 8, enrich: true });
      for (const result of searchResults) {
        for (const item of result.result) {
          if (!found.has(item.id)) {
            found.set(item.id, item.doc);
          }
        }
      }
    }

    const items = Array.from(found.values()).slice(0, 8);
    setResults(items);
    setIsOpen(items.length > 0);
    setSelectedIndex(-1);
  }, [query]);

  // Click outside to close
  useEffect(() => {
    function handleClickOutside(e) {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const navigate = useNavigate();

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

  function handleSelect(item) {
    navigate(getTypeLink(item.type, item.qualname));
    setQuery('');
    setIsOpen(false);
  }

  function handleKeyDown(e) {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setSelectedIndex((prev) => Math.min(prev + 1, results.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setSelectedIndex((prev) => Math.max(prev - 1, -1));
    } else if (e.key === 'Enter' && selectedIndex >= 0) {
      e.preventDefault();
      handleSelect(results[selectedIndex]);
    } else if (e.key === 'Escape') {
      setIsOpen(false);
      inputRef.current?.blur();
    }
  }

  // Keyboard shortcut: Ctrl/Cmd+K to focus search
  useEffect(() => {
    function handleGlobalKeyDown(e) {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
      }
    }
    document.addEventListener('keydown', handleGlobalKeyDown);
    return () => document.removeEventListener('keydown', handleGlobalKeyDown);
  }, []);

  return (
    <div ref={containerRef} className="relative w-full">
      <div className="relative">
        <svg className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
        <input
          ref={inputRef}
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={handleKeyDown}
          onFocus={() => results.length > 0 && setIsOpen(true)}
          placeholder="Search... ⌘K"
          className="w-full pl-9 pr-3 py-1.5 rounded-lg border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-surface-900 text-sm text-gray-900 dark:text-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
        />
      </div>

      {isOpen && results.length > 0 && (
        <div className="absolute top-full left-0 right-0 mt-1 bg-white dark:bg-surface-900 border border-gray-200 dark:border-gray-700 rounded-lg shadow-lg overflow-hidden z-50">
          {results.map((item, idx) => (
            <button
              key={`${item.type}:${item.qualname}`}
              onClick={() => handleSelect(item)}
              onMouseEnter={() => setSelectedIndex(idx)}
              className={`w-full text-left px-3 py-2 flex items-center gap-2 text-sm transition-colors ${
                idx === selectedIndex
                  ? 'bg-primary-50 dark:bg-primary-950'
                  : 'hover:bg-gray-50 dark:hover:bg-gray-800'
              }`}
            >
              <span className={getTypeBadge(item.type)}>{item.type}</span>
              <span className="font-mono text-gray-900 dark:text-white truncate">
                {item.qualname}
              </span>
              {item.summary && (
                <span className="text-gray-400 dark:text-gray-500 truncate hidden sm:inline">
                  — {item.summary}
                </span>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}