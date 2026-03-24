<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="budget-display">{{ formatCurrency(budget) }}</div>
        <label class="budget-label">{{ t('restocking.budgetLabel') }}</label>
        <input
          type="range"
          min="1000"
          max="100000"
          step="1000"
          v-model.number="budget"
          class="budget-slider"
        />
        <div class="slider-labels">
          <span>{{ formatCurrency(1000) }}</span>
          <span>{{ formatCurrency(100000) }}</span>
        </div>
      </div>

      <div class="stats-grid" v-if="plan">
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.totalSpent') }}</div>
          <div class="stat-value">{{ formatCurrency(plan.total_spent) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.remainingBudget') }}</div>
          <div class="stat-value">{{ formatCurrency(plan.remaining_budget) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.itemsToRestock') }}</div>
          <div class="stat-value">{{ plan.recommendations.length }}</div>
        </div>
      </div>

      <div class="card" v-if="plan">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }}</h3>
          <button
            class="action-btn"
            :disabled="!plan.recommendations.length || submitting"
            @click="submitOrder"
          >
            {{ submitting ? '...' : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="!plan.recommendations.length" class="no-recommendations">
          {{ t('restocking.noRecommendations') }}
        </div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.itemName') }}</th>
                <th>{{ t('restocking.table.demandGap') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.totalCost') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in plan.recommendations" :key="item.item_sku">
                <td><strong>{{ item.item_sku }}</strong></td>
                <td>{{ item.item_name }}</td>
                <td>{{ item.demand_gap }}</td>
                <td><strong>{{ item.recommended_quantity }}</strong></td>
                <td>{{ formatCurrency(item.unit_cost) }}</td>
                <td>{{ formatCurrency(item.total_cost) }}</td>
                <td>
                  <span :class="['badge', trendBadgeClass(item.trend)]">
                    {{ item.trend }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-if="orderSuccess" class="message-success">
        {{ t('restocking.orderPlaced') }}
      </div>
      <div v-if="orderError" class="message-error">
        {{ orderError }}
      </div>
    </div>
  </div>
</template>

<script>
import { ref, onMounted, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency } = useI18n()

    const budget = ref(10000)
    const loading = ref(true)
    const error = ref(null)
    const plan = ref(null)
    const submitting = ref(false)
    const orderSuccess = ref(false)
    const orderError = ref(null)

    let debounceTimer = null

    const formatCurrency = (value) => {
      const currency = currentCurrency.value || 'USD'
      return value.toLocaleString('en-US', {
        style: 'currency',
        currency,
        maximumFractionDigits: 0
      })
    }

    const trendBadgeClass = (trend) => {
      if (trend === 'increasing') return 'success'
      if (trend === 'decreasing') return 'warning'
      return 'info'
    }

    const loadRecommendations = async () => {
      try {
        loading.value = true
        error.value = null
        plan.value = await api.getRestockingRecommendations(budget.value)
      } catch (err) {
        error.value = 'Failed to load restocking recommendations: ' + err.message
      } finally {
        loading.value = false
      }
    }

    watch(budget, () => {
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(loadRecommendations, 300)
    })

    const submitOrder = async () => {
      if (!plan.value || !plan.value.recommendations.length) return

      submitting.value = true
      orderError.value = null

      try {
        const orderData = {
          budget: budget.value,
          items: plan.value.recommendations.map(item => ({
            item_sku: item.item_sku,
            item_name: item.item_name,
            quantity: item.recommended_quantity,
            unit_cost: item.unit_cost
          }))
        }
        await api.submitRestockingOrder(orderData)
        orderSuccess.value = true
        setTimeout(() => {
          orderSuccess.value = false
        }, 3000)
      } catch (err) {
        orderError.value = t('restocking.orderFailed') + ': ' + err.message
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadRecommendations)

    return {
      t,
      budget,
      loading,
      error,
      plan,
      submitting,
      orderSuccess,
      orderError,
      formatCurrency,
      trendBadgeClass,
      submitOrder
    }
  }
}
</script>

<style scoped>
.budget-card {
  text-align: center;
  margin-bottom: 1.5rem;
}

.budget-display {
  font-size: 2.5rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
  margin-bottom: 0.25rem;
}

.budget-label {
  display: block;
  font-size: 0.875rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 1rem;
}

.budget-slider {
  width: 100%;
  max-width: 600px;
  height: 6px;
  -webkit-appearance: none;
  appearance: none;
  background: #e2e8f0;
  border-radius: 3px;
  outline: none;
  cursor: pointer;
}

.budget-slider::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #2563eb;
  cursor: pointer;
  box-shadow: 0 1px 4px rgba(37, 99, 235, 0.4);
  transition: box-shadow 0.2s ease;
}

.budget-slider::-webkit-slider-thumb:hover {
  box-shadow: 0 1px 8px rgba(37, 99, 235, 0.6);
}

.budget-slider::-moz-range-thumb {
  width: 20px;
  height: 20px;
  border: none;
  border-radius: 50%;
  background: #2563eb;
  cursor: pointer;
  box-shadow: 0 1px 4px rgba(37, 99, 235, 0.4);
}

.budget-slider::-webkit-slider-runnable-track {
  height: 6px;
  border-radius: 3px;
  background: #e2e8f0;
}

.budget-slider::-moz-range-track {
  height: 6px;
  border-radius: 3px;
  background: #e2e8f0;
}

.slider-labels {
  display: flex;
  justify-content: space-between;
  max-width: 600px;
  margin: 0.5rem auto 0;
  font-size: 0.75rem;
  color: #94a3b8;
}

.no-recommendations {
  text-align: center;
  padding: 2rem;
  color: #64748b;
  font-size: 0.938rem;
}

.action-btn {
  background: #2563eb;
  color: white;
  border: none;
  padding: 8px 20px;
  border-radius: 6px;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s ease;
}

.action-btn:hover:not(:disabled) {
  background: #1d4ed8;
}

.action-btn:disabled {
  background: #94a3b8;
  cursor: not-allowed;
}

.message-success {
  background: #dcfce7;
  color: #166534;
  padding: 1rem 1.25rem;
  border-radius: 8px;
  font-size: 0.938rem;
  font-weight: 500;
  margin-top: 1rem;
}

.message-error {
  background: #fee2e2;
  color: #991b1b;
  padding: 1rem 1.25rem;
  border-radius: 8px;
  font-size: 0.938rem;
  font-weight: 500;
  margin-top: 1rem;
}
</style>
