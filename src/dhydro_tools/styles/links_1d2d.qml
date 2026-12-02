<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis styleCategories="Symbology">
  <renderer-v2 type="RuleRenderer">
    <rules>
      <rule symbol="0" filter="@map_scale &lt;= 1000" label="1D–2D links" />
    </rules>
    <symbols>
      <symbol name="0" type="line" alpha="0.65">
        <layer class="SimpleLine" enabled="1">
          <Option type="Map">
            <Option type="QString" name="line_color" value="184,184,184,255" />
            <Option type="QString" name="line_style" value="dot" />
            <Option type="QString" name="line_width" value="0.25" />
            <Option type="QString" name="line_width_unit" value="MM" />
          </Option>
        </layer>
        <layer class="MarkerLine" enabled="1">
          <Option type="Map">
            <Option type="QString" name="placements" value="FirstVertex" />
            <Option type="QString" name="placement" value="firstvertex" />
            <Option type="QString" name="rotate" value="1" />
          </Option>
          <symbol name="@0@1" type="marker" alpha="1">
            <layer class="SimpleMarker" enabled="1">
              <Option type="Map">
                <Option type="QString" name="name" value="arrowhead" />
                <Option type="QString" name="angle" value="180" />
                <Option type="QString" name="outline_color" value="184,184,184,255" />
                <Option type="QString" name="outline_width" value="0.25" />
                <Option type="QString" name="outline_width_unit" value="MM" />
                <Option type="QString" name="size" value="1.8" />
                <Option type="QString" name="size_unit" value="MM" />
              </Option>
            </layer>
          </symbol>
        </layer>
        <layer class="MarkerLine" enabled="1">
          <Option type="Map">
            <Option type="QString" name="placements" value="LastVertex" />
            <Option type="QString" name="placement" value="lastvertex" />
            <Option type="QString" name="rotate" value="1" />
          </Option>
          <symbol name="@0@2" type="marker" alpha="1">
            <layer class="SimpleMarker" enabled="1">
              <Option type="Map">
                <Option type="QString" name="name" value="arrowhead" />
                <Option type="QString" name="angle" value="0" />
                <Option type="QString" name="outline_color" value="184,184,184,255" />
                <Option type="QString" name="outline_width" value="0.25" />
                <Option type="QString" name="outline_width_unit" value="MM" />
                <Option type="QString" name="size" value="1.8" />
                <Option type="QString" name="size_unit" value="MM" />
              </Option>
            </layer>
          </symbol>
        </layer>
      </symbol>
    </symbols>
  </renderer-v2>
</qgis>
