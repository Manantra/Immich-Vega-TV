// SPDX-License-Identifier: GPL-3.0-only
// Decorative original geometric artwork using Views, not decoded images.
import React from 'react';
import {StyleSheet, View} from 'react-native';
import {tvColors as c} from './tvTheme';

export default function WelcomeArtwork({compact}: {compact: boolean}) {
  return <View testID="welcome-artwork" accessible={false} importantForAccessibility="no-hide-descendants"
    pointerEvents="none" style={[styles.root, compact && styles.compact]}>
    <View style={styles.backCard}/>
    <View style={styles.middleCard}/>
    <View style={styles.frontCard}>
      <View style={styles.landscape}>
        <View style={styles.sun}/>
        <View style={styles.hillBack}/>
        <View style={styles.hillFront}/>
        <View style={styles.horizon}/>
      </View>
      <View style={styles.captionLine}/>
      <View style={styles.captionShort}/>
    </View>
  </View>;
}
const styles = StyleSheet.create({
  root: {width:340,height:236,position:'relative',flexShrink:0},
  compact: {width:272,height:196},
  backCard: {position:'absolute',top:7,right:4,width:'78%',height:'82%',borderRadius:18,
    borderWidth:2,borderColor:'#446C70',backgroundColor:'#1D353D',transform:[{rotate:'8deg'}]},
  middleCard: {position:'absolute',top:22,left:8,width:'79%',height:'86%',borderRadius:18,
    backgroundColor:'#334B5A',borderWidth:2,borderColor:'#58798A',transform:[{rotate:'-7deg'}]},
  frontCard: {position:'absolute',top:17,left:25,width:'80%',height:'88%',padding:12,borderRadius:18,
    backgroundColor:c.surface,borderWidth:2,borderColor:'#7AC6B9'},
  landscape: {flex:1,borderRadius:10,overflow:'hidden',backgroundColor:'#E0A971'},
  sun: {position:'absolute',top:'16%',right:'17%',width:42,height:42,borderRadius:21,backgroundColor:'#F7E1AD'},
  hillBack: {position:'absolute',width:'76%',height:'100%',left:'-10%',top:'51%',backgroundColor:'#467B80',transform:[{rotate:'24deg'}]},
  hillFront: {position:'absolute',width:'93%',height:'95%',right:'-16%',top:'62%',backgroundColor:'#214D54',transform:[{rotate:'-21deg'}]},
  horizon: {position:'absolute',bottom:0,height:'14%',width:'100%',backgroundColor:'#193C45'},
  captionLine: {height:5,width:'58%',marginTop:10,borderRadius:3,backgroundColor:c.accent},
  captionShort: {height:4,width:'33%',marginTop:6,borderRadius:2,backgroundColor:'#7995A5'},
});
