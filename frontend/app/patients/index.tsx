import React, { useState, useEffect, useMemo } from 'react';
import { View, ScrollView, Text, RefreshControl } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import Header from '@/components/Header';
import SearchBar from '@/components/searchbar';
import PatientCard from '@/components/PatientCard';
import Button from '@/components/Button';
import EmptyState from '@/components/EmptyState';
import Loader from '@/components/Loader';
import { patientsService, PatientListItem } from '@/services/patients';

export default function PatientsListScreen() {
  const router = useRouter();
  const [searchQuery, setSearchQuery] = useState('');
  const [patients, setPatients] = useState<PatientListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadPatients = async (search?: string) => {
    try {
      setError(null);
      const response = await patientsService.getPatients({
        search: search || undefined,
        page: 1,
        limit: 100, // Load all for now
      });
      setPatients(response.items);
    } catch (err: any) {
      console.error('Error loading patients:', err);
      setError(err.message || 'Failed to load patients');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadPatients();
  }, []);

  const handleRefresh = () => {
    setRefreshing(true);
    loadPatients(searchQuery);
  };

  const filteredPatients = useMemo(() => {
    if (!searchQuery.trim()) {
      return patients;
    }

    const query = searchQuery.toLowerCase();
    return patients.filter(
      (patient) =>
        patient.patient_id.toLowerCase().includes(query) ||
        patient.demographics.gender.toLowerCase().includes(query) ||
        patient.conditions.some((c) => c.toLowerCase().includes(query))
    );
  }, [patients, searchQuery]);

  if (loading) {
    return (
      <SafeAreaView className="flex-1 bg-background">
        <Header title="Patients" showBack />
        <View className="flex-1 items-center justify-center">
          <Loader />
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView className="flex-1 bg-background">
      <Header title="Patients" showBack />
      <View className="px-6 pt-4 pb-4">
        <SearchBar
          placeholder="Search patients by ID, or condition..."
          value={searchQuery}
          onChangeText={setSearchQuery}
        />
      </View>
      <ScrollView
        contentContainerStyle={{ paddingBottom: 20 }}
        showsVerticalScrollIndicator={false}
        refreshControl={
          <RefreshControl refreshing={refreshing} onRefresh={handleRefresh} />
        }
      >
        <View className="px-6">
          <View className="flex-row justify-between items-center mb-4">
            <Text className="text-base font-semibold text-text">
              {filteredPatients.length} Patient{filteredPatients.length !== 1 ? 's' : ''}
            </Text>
            <Button
              variant="primary"
              size="sm"
              onPress={() => router.push('/patients/new' as any)}
            >
              + Add Patient
            </Button>
          </View>

          {error && (
            <View className="mb-4 p-4 bg-error/10 rounded-lg">
              <Text className="text-error text-sm">{error}</Text>
            </View>
          )}

          {filteredPatients.length > 0 ? (
            filteredPatients.map((patient) => (
              <PatientCard
                key={patient.id}
                patient={{
                  id: patient.id,
                  name: `Patient ${patient.patient_id}`, // Map to PatientCard format
                  age: patient.demographics.age,
                  gender: patient.demographics.gender,
                  email: '',
                  phone: '',
                  address: '',
                  conditions: patient.conditions,
                  riskScore: undefined,
                  riskClass: undefined,
                  createdAt: patient.created_at,
                }}
                onPress={() => router.push(`/patients/${patient.patient_id}` as any)}
              />
            ))
          ) : (
            <EmptyState
              title="No patients found"
              message={
                searchQuery
                  ? 'Try adjusting your search terms'
                  : 'Add your first patient to get started'
              }
            />
          )}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}
