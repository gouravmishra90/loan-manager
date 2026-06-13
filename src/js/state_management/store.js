/**
 * Lightweight observable store (observer pattern).
 * No external framework dependencies.
 * 
 * Usage:
 *   const { getState, setState, subscribe } = createStore({ count: 0 });
 *   const unsubscribe = subscribe((newState) => console.log(newState));
 *   setState({ count: 1 }); // triggers subscriber
 *   unsubscribe(); // stop listening
 */

/**
 * Create a reactive store with subscriber notification.
 * @param {object} initialState - The initial state object
 * @returns {{ getState: Function, setState: Function, subscribe: Function }}
 */
export function createStore(initialState = {}) {
    let state = { ...initialState };
    const listeners = new Set();

    /**
     * Get the current state (returns a shallow copy).
     */
    function getState() {
        return { ...state };
    }

    /**
     * Update the state by merging partial updates.
     * Notifies all subscribers after the update.
     * @param {object} partial - Partial state update to merge
     */
    function setState(partial) {
        state = { ...state, ...partial };
        listeners.forEach(listener => {
            try {
                listener(getState());
            } catch (err) {
                console.error('Store subscriber error:', err);
            }
        });
    }

    /**
     * Subscribe to state changes.
     * @param {Function} listener - Called with the new state on every update
     * @returns {Function} Unsubscribe function
     */
    function subscribe(listener) {
        listeners.add(listener);
        return () => listeners.delete(listener);
    }

    return { getState, setState, subscribe };
}
