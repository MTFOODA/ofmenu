/**
 * src/context/CustomerContext.jsx
 * ---------------------------------------------------------------------------
 * Customer ordering journey context. Holds the selected restaurant + branch
 * + resource (table) so navigation between customer pages never loses
 * the session context. The backend is the source of truth; this is a UI
 * convenience layer that mirrors the legacy URL-param based context.
 *
 * The context is also recoverable from the server-side active customer session
 * (API.customerActiveSession) when URL params are missing.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { API } from '../api/endpoints.js';

const CustomerContext = createContext(null);

export function CustomerProvider({ children }) {
  const [restaurantId, setRestaurantId] = useState(null);
  const [branchId, setBranchId] = useState(null);
  const [resourceId, setResourceId] = useState(null);
  const [resourceType, setResourceType] = useState(null);
  const [resourceNumber, setResourceNumber] = useState(null);
  const [restaurantName, setRestaurantName] = useState(null);
  const [branchName, setBranchName] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const selectRestaurant = useCallback((id, name) => {
    setRestaurantId(id);
    setRestaurantName(name);
    // Reset downstream context when restaurant changes
    setBranchId(null);
    setBranchName(null);
    setResourceId(null);
    setResourceType(null);
    setResourceNumber(null);
  }, []);

  const selectBranch = useCallback((id, name) => {
    setBranchId(id);
    setBranchName(name);
    // Reset downstream context when branch changes
    setResourceId(null);
    setResourceType(null);
    setResourceNumber(null);
  }, []);

  const selectResource = useCallback((id, type, number) => {
    setResourceId(id);
    setResourceType(type);
    setResourceNumber(number);
  }, []);

  const clearContext = useCallback(() => {
    setRestaurantId(null);
    setRestaurantName(null);
    setBranchId(null);
    setBranchName(null);
    setResourceId(null);
    setResourceType(null);
    setResourceNumber(null);
    setError('');
  }, []);

  // Attempt to restore context from the server-side active customer session.
  const restoreFromSession = useCallback(async () => {
    try {
      const res = await API.customerActiveSession();
      if (res && res.active && res.session) {
        const s = res.session;
        const rid = s.resource_id || (s.resource && s.resource.id);
        if (s.restaurant_id) {
          setRestaurantId(s.restaurant_id);
          setRestaurantName(s.restaurant_name || null);
        }
        if (s.branch_id) {
          setBranchId(s.branch_id);
          setBranchName(s.branch_name || null);
        }
        if (rid) {
          setResourceId(rid);
          setResourceType(s.resource_type || (s.resource && s.resource.resource_type));
          setResourceNumber(s.resource_number || (s.resource && s.resource.resource_number));
        }
        return true;
      }
    } catch {
      // Not logged in or no session — no context to restore.
    }
    return false;
  }, []);

  const hasRestaurant = restaurantId != null;
  const hasBranch = branchId != null;
  const hasResource = resourceId != null;
  const hasFullContext = hasRestaurant && hasBranch && hasResource;

  const value = useMemo(() => ({
    restaurantId,
    restaurantName,
    branchId,
    branchName,
    resourceId,
    resourceType,
    resourceNumber,
    loading,
    error,
    setError,
    setLoading,
    hasRestaurant,
    hasBranch,
    hasResource,
    hasFullContext,
    selectRestaurant,
    selectBranch,
    selectResource,
    clearContext,
    restoreFromSession,
  }), [
    restaurantId, restaurantName, branchId, branchName,
    resourceId, resourceType, resourceNumber, loading, error,
    hasRestaurant, hasBranch, hasResource, hasFullContext,
    selectRestaurant, selectBranch, selectResource,
    clearContext, restoreFromSession,
  ]);

  return <CustomerContext.Provider value={value}>{children}</CustomerContext.Provider>;
}

export function useCustomer() {
  const ctx = useContext(CustomerContext);
  if (!ctx) throw new Error('useCustomer must be used inside <CustomerProvider>');
  return ctx;
}
