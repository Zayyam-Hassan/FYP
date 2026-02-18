import React, { useState } from 'react';
import { View, ScrollView, Text, Alert } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import Header from '@/components/Header';
import Button from '@/components/Button';
import Input from '@/components/Input';
import Card from '@/components/Card';
import RiskIndicator from '@/components/RiskIndicator';
import Loader from '@/components/Loader';
import { aiResultsService } from '@/services/aiResults';
import { patientsService } from '@/services/patients';

export default function RiskPredictionScreen() {
  const router = useRouter();
  const [patientId, setPatientId] = useState('');
  const [loading, setLoading] = useState(false);
  const [riskData, setRiskData] = useState<any>(null);
  const [patients, setPatients] = useState<any[]>([]);

  React.useEffect(() => {
    loadPatients();
  }, []);

  const loadPatients = async () => {
    try {
      const response = await patientsService.getPatients({ limit: 100 });
      setPatients(response.items);
    } catch (error) {
      console.error('Error loading patients:', error);
    }
  };

  const handlePredict = async () => {
    if (!patientId.trim()) {
      Alert.alert('Error', 'Please enter a patient ID');
      return;
    }

    setLoading(true);
    setRiskData(null);

    try {
      const result = await aiResultsService.predictRisk(patientId);
      setRiskData({
        risk_score: result.risk_score,
        risk_class: result.risk_class,
        confidence: result.confidence,
        factors: result.factors,
        recommendations: result.recommendations,
        clinicalSummary: result.clinical_summary,
      });
    } catch (error: any) {
      console.error('Error predicting risk:', error);
      Alert.alert('Error', error.message || 'Failed to predict risk. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <SafeAreaView className="flex-1 bg-background">
      <Header title="Risk Prediction" showBack />
      <ScrollView
        contentContainerStyle={{ paddingBottom: 20 }}
        showsVerticalScrollIndicator={false}
      >
        <View className="px-6 pt-4">
          <Card className="mb-4">
            <Text className="text-base font-semibold text-text mb-4">
              Enter Patient ID
            </Text>
            <View className="mb-4">
              <Input
                type="text"
                label="Patient ID"
                placeholder="Enter patient ID (e.g., UoM2301)"
                value={patientId}
                onChangeText={setPatientId}
              />
            </View>
            {patients.length > 0 && (
              <View className="mb-4">
                <Text className="text-sm text-text-secondary mb-2">Or select from list:</Text>
                <View className="flex-row flex-wrap">
                  {patients.slice(0, 5).map((patient) => (
                    <Button
                      key={patient.id}
                      variant="outline"
                      size="sm"
                      onPress={() => setPatientId(patient.patient_id)}
                      className="mr-2 mb-2"
                    >
                      {patient.patient_id}
                    </Button>
                  ))}
                </View>
              </View>
            )}
            <Button
              onPress={handlePredict}
              loading={loading}
              disabled={!patientId.trim()}
              fullWidth
            >
              Predict Risk
            </Button>
          </Card>

          {loading && (
            <View className="items-center py-8">
              <Loader />
              <Text className="text-sm text-text-secondary mt-4">
                Analyzing patient data...
              </Text>
            </View>
          )}

          {riskData && !loading && (
            <Card>
              <RiskIndicator risk={riskData} showDetails />
            </Card>
          )}

          {riskData && riskData.recommendations && riskData.recommendations.length > 0 && (
            <Card className="mt-4">
              <Text className="text-base font-semibold text-text mb-3">
                Recommendations
              </Text>
              {riskData.recommendations.map((rec: string, index: number) => (
                <View key={index} className="flex-row items-start mb-2">
                  <Text className="text-primary mr-2">•</Text>
                  <Text className="text-sm text-text-secondary flex-1">
                    {rec}
                  </Text>
                </View>
              ))}
            </Card>
          )}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}
