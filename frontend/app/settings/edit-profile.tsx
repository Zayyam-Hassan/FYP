import React, { useState } from 'react';
import { View, ScrollView, Text, TextInput, KeyboardAvoidingView, Platform, TouchableOpacity } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import Header from '@/components/Header';
import Card from '@/components/Card';
import Button from '@/components/Button';
import Avatar from '@/components/Avatar';

export default function EditProfileScreen() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [formData, setFormData] = useState({
    firstName: 'John',
    lastName: 'Doe',
    email: 'john.doe@example.com',
    phone: '+1 234 567 8900',
    dateOfBirth: '1990-01-15',
    address: '123 Main Street',
    city: 'New York',
    state: 'NY',
    zipCode: '10001',
  });
  const [errors, setErrors] = useState<{ [key: string]: string }>({});

  const validateForm = () => {
    const newErrors: { [key: string]: string } = {};
    
    if (!formData.firstName.trim()) {
      newErrors.firstName = 'First name is required';
    }
    if (!formData.lastName.trim()) {
      newErrors.lastName = 'Last name is required';
    }
    if (!formData.email.trim()) {
      newErrors.email = 'Email is required';
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) {
      newErrors.email = 'Please enter a valid email';
    }
    if (!formData.phone.trim()) {
      newErrors.phone = 'Phone number is required';
    }
    
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSave = () => {
    if (!validateForm()) return;
    
    setLoading(true);
    // Simulate API call
    setTimeout(() => {
      setLoading(false);
      router.back();
    }, 1500);
  };

  const updateField = (field: string, value: string) => {
    setFormData({ ...formData, [field]: value });
    if (errors[field]) {
      setErrors({ ...errors, [field]: '' });
    }
  };

  return (
    <SafeAreaView className="flex-1 bg-background" edges={['top']}>
      <Header title="Edit Profile" showBack />
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        style={{ flex: 1 }}
      >
        <ScrollView
          contentContainerStyle={{ paddingBottom: 40 }}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          {/* Profile Picture Section */}
          <View className="px-6 pt-6 pb-4">
            <Card>
              <View className="items-center py-4">
                <Avatar name={`${formData.firstName} ${formData.lastName}`} size="xl" className="mb-4" />
                <TouchableOpacity>
                  <Text className="text-primary font-medium text-base">Change Photo</Text>
                </TouchableOpacity>
              </View>
            </Card>
          </View>

          {/* Personal Information */}
          <View className="px-6 pt-2">
            <Text className="text-sm font-semibold text-text-secondary mb-3 px-2">
              Personal Information
            </Text>
            <Card>
              <View className="mb-4">
                <Text className="text-sm font-medium text-text mb-2">
                  First Name <Text className="text-error">*</Text>
                </Text>
                <View className={`flex-row items-center border-2 rounded-lg px-4 py-3 bg-background ${
                  errors.firstName ? 'border-error' : 'border-border'
                }`}>
                  <TextInput
                    className="flex-1 text-base text-text"
                    placeholder="Enter first name"
                    placeholderTextColor="#9CA3AF"
                    value={formData.firstName}
                    onChangeText={(text) => updateField('firstName', text)}
                    returnKeyType="next"
                    {...(Platform.OS === 'android' && { autoComplete: 'off' as any, importantForAutofill: 'no' as any })}
                    {...(Platform.OS === 'ios' && { textContentType: 'none' as any })}
                  />
                </View>
                {errors.firstName && (
                  <Text className="text-error text-sm mt-1">{errors.firstName}</Text>
                )}
              </View>

              <View className="mb-4">
                <Text className="text-sm font-medium text-text mb-2">
                  Last Name <Text className="text-error">*</Text>
                </Text>
                <View className={`flex-row items-center border-2 rounded-lg px-4 py-3 bg-background ${
                  errors.lastName ? 'border-error' : 'border-border'
                }`}>
                  <TextInput
                    className="flex-1 text-base text-text"
                    placeholder="Enter last name"
                    placeholderTextColor="#9CA3AF"
                    value={formData.lastName}
                    onChangeText={(text) => updateField('lastName', text)}
                    returnKeyType="next"
                    {...(Platform.OS === 'android' && { autoComplete: 'off' as any, importantForAutofill: 'no' as any })}
                    {...(Platform.OS === 'ios' && { textContentType: 'none' as any })}
                  />
                </View>
                {errors.lastName && (
                  <Text className="text-error text-sm mt-1">{errors.lastName}</Text>
                )}
              </View>

              <View className="mb-4">
                <Text className="text-sm font-medium text-text mb-2">
                  Email <Text className="text-error">*</Text>
                </Text>
                <View className={`flex-row items-center border-2 rounded-lg px-4 py-3 bg-background ${
                  errors.email ? 'border-error' : 'border-border'
                }`}>
                  <TextInput
                    className="flex-1 text-base text-text"
                    placeholder="Enter email"
                    placeholderTextColor="#9CA3AF"
                    value={formData.email}
                    onChangeText={(text) => updateField('email', text)}
                    keyboardType="email-address"
                    autoCapitalize="none"
                    returnKeyType="next"
                    {...(Platform.OS === 'android' && { autoComplete: 'off' as any, importantForAutofill: 'no' as any })}
                    {...(Platform.OS === 'ios' && { textContentType: 'none' as any })}
                  />
                </View>
                {errors.email && (
                  <Text className="text-error text-sm mt-1">{errors.email}</Text>
                )}
              </View>

              <View className="mb-4">
                <Text className="text-sm font-medium text-text mb-2">
                  Phone Number <Text className="text-error">*</Text>
                </Text>
                <View className={`flex-row items-center border-2 rounded-lg px-4 py-3 bg-background ${
                  errors.phone ? 'border-error' : 'border-border'
                }`}>
                  <TextInput
                    className="flex-1 text-base text-text"
                    placeholder="Enter phone number"
                    placeholderTextColor="#9CA3AF"
                    value={formData.phone}
                    onChangeText={(text) => updateField('phone', text)}
                    keyboardType="phone-pad"
                    returnKeyType="next"
                    {...(Platform.OS === 'android' && { autoComplete: 'off' as any, importantForAutofill: 'no' as any })}
                    {...(Platform.OS === 'ios' && { textContentType: 'none' as any })}
                  />
                </View>
                {errors.phone && (
                  <Text className="text-error text-sm mt-1">{errors.phone}</Text>
                )}
              </View>

              <View className="mb-4">
                <Text className="text-sm font-medium text-text mb-2">
                  Date of Birth
                </Text>
                <View className="flex-row items-center border-2 border-border rounded-lg px-4 py-3 bg-background">
                  <TextInput
                    className="flex-1 text-base text-text"
                    placeholder="YYYY-MM-DD"
                    placeholderTextColor="#9CA3AF"
                    value={formData.dateOfBirth}
                    onChangeText={(text) => updateField('dateOfBirth', text)}
                    returnKeyType="next"
                    {...(Platform.OS === 'android' && { autoComplete: 'off' as any, importantForAutofill: 'no' as any })}
                    {...(Platform.OS === 'ios' && { textContentType: 'none' as any })}
                  />
                </View>
              </View>
            </Card>
          </View>

          {/* Address Information */}
          <View className="px-6 pt-4">
            <Text className="text-sm font-semibold text-text-secondary mb-3 px-2">
              Address Information
            </Text>
            <Card>
              <View className="mb-4">
                <Text className="text-sm font-medium text-text mb-2">
                  Street Address
                </Text>
                <View className="flex-row items-center border-2 border-border rounded-lg px-4 py-3 bg-background">
                  <TextInput
                    className="flex-1 text-base text-text"
                    placeholder="Enter street address"
                    placeholderTextColor="#9CA3AF"
                    value={formData.address}
                    onChangeText={(text) => updateField('address', text)}
                    returnKeyType="next"
                    {...(Platform.OS === 'android' && { autoComplete: 'off' as any, importantForAutofill: 'no' as any })}
                    {...(Platform.OS === 'ios' && { textContentType: 'none' as any })}
                  />
                </View>
              </View>

              <View className="mb-4">
                <Text className="text-sm font-medium text-text mb-2">
                  City
                </Text>
                <View className="flex-row items-center border-2 border-border rounded-lg px-4 py-3 bg-background">
                  <TextInput
                    className="flex-1 text-base text-text"
                    placeholder="Enter city"
                    placeholderTextColor="#9CA3AF"
                    value={formData.city}
                    onChangeText={(text) => updateField('city', text)}
                    returnKeyType="next"
                    {...(Platform.OS === 'android' && { autoComplete: 'off' as any, importantForAutofill: 'no' as any })}
                    {...(Platform.OS === 'ios' && { textContentType: 'none' as any })}
                  />
                </View>
              </View>

              <View className="flex-row mb-4">
                <View className="flex-1 mr-2">
                  <Text className="text-sm font-medium text-text mb-2">
                    State
                  </Text>
                  <View className="flex-row items-center border-2 border-border rounded-lg px-4 py-3 bg-background">
                    <TextInput
                      className="flex-1 text-base text-text"
                      placeholder="State"
                      placeholderTextColor="#9CA3AF"
                      value={formData.state}
                      onChangeText={(text) => updateField('state', text)}
                      returnKeyType="next"
                      {...(Platform.OS === 'android' && { autoComplete: 'off' as any, importantForAutofill: 'no' as any })}
                      {...(Platform.OS === 'ios' && { textContentType: 'none' as any })}
                    />
                  </View>
                </View>
                <View className="flex-1 ml-2">
                  <Text className="text-sm font-medium text-text mb-2">
                    ZIP Code
                  </Text>
                  <View className="flex-row items-center border-2 border-border rounded-lg px-4 py-3 bg-background">
                    <TextInput
                      className="flex-1 text-base text-text"
                      placeholder="ZIP"
                      placeholderTextColor="#9CA3AF"
                      value={formData.zipCode}
                      onChangeText={(text) => updateField('zipCode', text)}
                      keyboardType="numeric"
                      returnKeyType="done"
                      {...(Platform.OS === 'android' && { autoComplete: 'off' as any, importantForAutofill: 'no' as any })}
                      {...(Platform.OS === 'ios' && { textContentType: 'none' as any })}
                    />
                  </View>
                </View>
              </View>
            </Card>
          </View>

          {/* Save Button */}
          <View className="px-6 pt-6">
            <Button onPress={handleSave} loading={loading} fullWidth size="lg">
              Save Changes
            </Button>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

