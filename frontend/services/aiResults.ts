/**
 * AI Results API service
 */
import { apiClient } from './api';

export interface RiskPredictionRequest {
  patient_id: string;
}

export interface RiskPredictionResponse {
  patient_id: string;
  risk_score: number;
  risk_class: 'low' | 'medium' | 'high';
  confidence: number;
  factors: {
    clinical: string[];
    lifestyle: string[];
    genetic: string[];
  };
  recommendations: string[];
  clinical_summary: string;
}

export interface CompatibilityResponse {
  patient_id: string;
  medication_id: string;
  compatibility_score: number;
  summary: string;
  contraindications: string[];
  interactions: string[];
}

class AIResultsService {
  async predictRisk(patientId: string): Promise<RiskPredictionResponse> {
    return await apiClient.post<RiskPredictionResponse>('/ai/predict-risk', {
      patient_id: patientId,
    });
  }

  async checkCompatibility(
    patientId: string,
    medicationId: string
  ): Promise<CompatibilityResponse> {
    return await apiClient.get<CompatibilityResponse>(
      `/ai/compatibility/${patientId}/${medicationId}`
    );
  }
}

export const aiResultsService = new AIResultsService();

