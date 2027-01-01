import { createRouter, createWebHistory } from 'vue-router'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/map' },
    {
      path: '/lists',
      name: 'lists',
      component: () => import('@/views/ListsView.vue'),
    },
    {
      path: '/map',
      name: 'map',
      component: () => import('@/views/MapView.vue'),
    },
    {
      path: '/live-tracking',
      name: 'live-tracking',
      component: () => import('@/views/LiveTrackingView.vue'),
    },
    { path: '/eggs', redirect: { path: '/live-tracking', query: { tab: 'eggs' } } },
    {
      path: '/cakes',
      name: 'cakes',
      component: () => import('@/views/CakesView.vue'),
    },
    {
      path: '/breeding',
      name: 'breed',
      component: () => import('@/views/BreedingView.vue'),
    },
    {
      path: '/base-boost',
      name: 'base-boost',
      component: () => import('@/views/BaseBoostView.vue'),
    },
    {
      path: '/pal-condenser',
      name: 'pal-condenser',
      component: () => import('@/views/PalCondenserView.vue'),
    },
    {
      path: '/item-crafter',
      name: 'item-crafter',
      component: () => import('@/views/ItemCrafterView.vue'),
    },
    { path: '/:pathMatch(.*)*', redirect: '/map' },
  ],
})
