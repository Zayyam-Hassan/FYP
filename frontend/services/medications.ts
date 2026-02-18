/**
 * Medications API service
 */
import { apiClient } from './api';

export interface Medication {
  id: string;
  medication_id: string;
  name: string;
  brand_name?: string;
  description?: string;
  side_effects: string[];
  warnings: string[];
  how_to_use?: string;
  neo4j_medication_uri?: string;
  neo4j_node_id?: string;
  created_at: string;
  updated_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

class MedicationsService {
  async getMedications(params?: {
    search?: string;
    page?: number;
    limit?: number;
  }): Promise<PaginatedResponse<Medication>> {
    const queryParams = new URLSearchParams();
    if (params?.search) queryParams.append('search', params.search);
    if (params?.page) queryParams.append('page', params.page.toString());
    if (params?.limit) queryParams.append('limit', params.limit.toString());

    const query = queryParams.toString();
    return await apiClient.get<PaginatedResponse<Medication>>(
      `/medications${query ? `?${query}` : ''}`
    );
  }

  async getMedication(medicationId: string): Promise<Medication> {
    return await apiClient.get<Medication>(`/medications/${medicationId}`);
  }
}

export const medicationsService = new MedicationsService();


