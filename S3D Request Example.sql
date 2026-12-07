
Select jnpart.itemname,
jnpart.oid,
jpipeComp.COMMODITYCLASS,
jAreaName.ItemName Area,
jUnitName.ItemName Unit,
jSystemName.ItemName PipeSystem,
jPLNamedItem.ItemName PipeLine,
jRunNameItem.ItemName PipeRun_Name,
clfc.shortstringvalue Fluid,
jrpd.ShortCode  CompType,
(case when cl_comType.shortstringvalue is not null then cast(cl_comType.shortstringvalue as varchar(100)) else 'SpecialComp' end) ShCode,
note.Text As Note,
(case when jicls.TagNumber is not null then cast(jicls.TagNumber as varchar(100)) else (case when jpcls.TagNumber is not null then cast(jpcls.TagNumber as varchar(100)) else (case when jpipeComp.COMMODITYCLASS =-1 or jpipeComp.COMMODITYCLASS =5 or jpipeComp.COMMODITYCLASS = 100 or jpipeComp.COMMODITYCLASS = 150 Then cast(jnpart.itemname as varchar(100)) else ' ' end) end) end)  TagNumber,
jPipeSpec.SpecName,
(case when xusp.Oidorigin is null then jpipecomp.primarysize else Port1.Npd End) primarysize,
(case when xusp.Oidorigin is null then jpipecomp.secondarysize else (case when Port2.oidowner is null then 0 else Port2.Npd End) End) secondarysize,
(case when xusp.Oidorigin is null then jpipecomp.prisizenpdunits else Port1.NpdUnitType End) prisizenpdunits,
jpipeComp.IndustryCommodityCode,
(case when Port1.EndPrep is null then ' ' else cast(Port1.EndPrep as varchar(100)) End) EndPrep,
(case when Port2.EndPrep is null then ' ' else cast(Port2.EndPrep as varchar(100)) End) EndPrep2,
(case when Port1.PressureRat is null then '-' else (case when Port1.PressureRat='Undefined'  then '-' else cast(Port1.PressureRat as varchar(100)) End) End) PressureRat,
(case when xusp.Oidorigin is null then (case when clst1.ShortStringValue ='Undefined' then '-' else cast(clst1.ShortStringValue as varchar(100)) end) else (case when Port1.Schedule is null then '-' else (case when Port1.Schedule ='Undefined' then '-' else cast(Port1.Schedule as varchar(100)) End) End) End) Schedule,
(case when xusp.Oidorigin is null then (case when clst2.ShortStringValue ='Undefined' then '-' else cast(clst2.ShortStringValue as varchar(100)) end) else (case when Port2.Schedule is null then '-' else (case when Port2.Schedule ='Undefined' then '-' else cast(Port2.Schedule as varchar(100)) End )End) End) Schedule2,
(case when clip.longstringvalue is null then '-' else cast(clip.longstringvalue as varchar(100)) End) InsulPurpose,
clim.longstringvalue InsulMaterial,
jri.insulationthickness InsulThk,
coalesce(jwcg.DryWeight,0) DryWeight,
(case when jrsp.Length is null then 1 else jrsp.Length end) Quantity,
(case when xusp.Oidorigin is null then 'Auto' else 'Manual' end) Placement,
clrr.LongStringValue ReportingRequirements 
FROM jnameditem jnpart 
join jdobject jdo on jdo.oid=jnpart.oid
left join XContainsNote x2 on x2.oidorigin=jdo.oid 
left join JGeneralNote note on note.oid=x2.oiddestination and note.Name='Note 1'
left join JRtePartData jrpd on jrpd.oid=jnpart.oid 
left join JMTOInfo mtoInfo on mtoInfo.oid=jnpart.oid
left join CL_ReportingRequirement clrr on clrr.ValueID = mtoInfo.ReportingRequirements 
JOIN XMadeFrom xmfr ON (xmfr.OidOrigin = jnpart.Oid)
JOIN JDPipeComponent jpipeComp ON (jpipeComp.Oid = xmfr.OidDestination)
left join JRteStockPartOccur jrsp on jrsp.oid=jnpart.oid
join XDfnsMatlCntrlDataForComponent xdmcd on xdmcd.oidorigin=xmfr.oiddestination
left join JInstrumentClass jicls on jicls.oid=xdmcd.oiddestination
left join JPipingSpecialtyClass jpcls on jpcls.oid=xdmcd.oiddestination
left join XUserSpecifiedParts xusp on xusp.OidDestination=xmfr.oiddestination
JOIN XOwnsParts xownsParts ON (xownsParts.oiddestination = jnpart.oid)
JOIN JRTEPIPERUN jpipeRun ON (jpiperun.oid=xownsParts.oidorigin)
JOIN JNamedItem jRunNameItem ON (jRunNameItem.oid = jpipeRun.oid)
Join XSystemHierarchy xsh ON (xsh.oiddestination=jpipeRun.oid)
Join JPipelineSystem jpls on jpls.oid=xsh.oidorigin
left Join XSystemHierarchy xshSystem ON (xshSystem.oiddestination=jpls.oid)
left Join XSystemHierarchy xshUnit ON (xshUnit.oiddestination=xshSystem.oidorigin)
left Join XSystemHierarchy xshArea ON (xshArea.oiddestination=xshUnit.oidorigin)
left JOIN JNamedItem jSystemName ON (jSystemName.oid=xshSystem.oidorigin)
left JOIN JNamedItem jUnitName ON (jUnitName.oid=xshUnit.oidorigin)
left JOIN JNamedItem jAreaName ON (jAreaName.oid=xshArea.oidOrigin)
JOIN JNamedItem jPLNamedItem ON (jPLnamedItem.oid = jpls.oid)
left join CL_FluidCode clfc ON clfc.ValueID = jpls.FluidCode
LEFT JOIN CL_PipingCommodityType cl_comType ON (cl_comType.valueid=jpipecomp.commoditytype)
JOIN XPathRunUsesSpec xUsesSpec ON (xUsesSpec.oidorigin = jpipeRun.oid)
JOIN JDSpec jSpec ON (jSpec.oid = xUsesSpec.oiddestination)
JOIN JDPipeSpec jPipeSpec ON (jPipeSpec.oid = jSpec.oid)
LEFT JOIN JRteInsulation jri on jri.oid=jpipeRun.oid 
LEFT JOIN CL_InsulationPurpose clip ON clip.ValueID = jri.InsulationPurpose 
LEFT JOIN CL_InsulationMaterial clim ON clim.ValueID = jri.InsulationMaterial 
LEFT join JWeightCG jwcg on jwcg.oid=jnpart.oid
LEFT JOIN CL_ScheduleThickness clst1 ON clst1.ValueID=jpipecomp.FIRSTSIZESCHEDULE
LEFT JOIN CL_ScheduleThickness clst2 ON clst2.ValueID=jpipecomp.SECONDSIZESCHEDULE
left Join ( 
      Select jdp2.oidowner,
             jdpp2.NPD NPD,
             jdpp2.NpdUnitType,
             clep.ShortStringValue EndPrep,
             clpr.ShortStringValue PressureRat,
             clst.ShortStringValue Schedule
      from JDistribPort3 jdp2 
      join JDPipePort jdpp2 on (jdpp2.oid=jdp2.oid and jdpp2.PortIndex=2)
      LEFT JOIN CL_EndPreparation clep ON clep.ValueID = jdpp2.EndPrep 
      LEFT JOIN CL_ScheduleThickness clst ON clst.ValueID = jdpp2.ScheduleThickness       
      LEFT JOIN CL_PressureRating clpr ON clpr.ValueID = jdpp2.PressureRating
  ) Port2 on Port2.oidowner=jnpart.oid
Join ( 
      Select jdp1.oidowner,
              jdpp1.NPD NPD,
              jdpp1.NpdUnitType,
             clep.ShortStringValue EndPrep,
             clpr.ShortStringValue PressureRat,
             clst.ShortStringValue Schedule
      from JDistribPort3 jdp1 
      join JDPipePort jdpp1 on (jdpp1.oid=jdp1.oid and jdpp1.PortIndex=1)
      LEFT JOIN CL_EndPreparation clep ON clep.ValueID = jdpp1.EndPrep 
      LEFT JOIN CL_ScheduleThickness clst ON clst.ValueID = jdpp1.ScheduleThickness       
      LEFT JOIN CL_PressureRating clpr ON clpr.ValueID = jdpp1.PressureRating
  ) Port1 on (Port1.oidowner=jnpart.oid)
WHERE  jnpart.oid IN ('FilterQuery')
ORDER BY jPLNamedItem.ItemName, cl_comType.shortstringvalue
